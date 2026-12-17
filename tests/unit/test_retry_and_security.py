"""Unit tests for bounded reader retries and HTTP target DNS/private-IP validation."""

from __future__ import annotations

import socket
from pathlib import Path

import httpx
import pytest

from contextproof.config import ApplicationConfig, GateConfig, ModelConfig
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.errors import SecurityError
from contextproof.evaluation.metrics import aggregate_metrics
from contextproof.execution.retry import classify_retry, retry_allowed
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import RunManifest, RunStatus, VerdictStatus
from contextproof.planning import build_run_plan
from contextproof.suite import hash_suite, load_suite
from contextproof.targets.http_application import _validate_target_url
from contextproof.targets.openai_compatible import OpenAICompatibleTarget, TransportError
from contextproof.tokenization import load_tokenizer

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_retry_classification_reader_vs_application() -> None:
    conn_refused = TransportError(
        "refused", is_transient_transport=True, transport_reason="connection_refused"
    )
    assert classify_retry(conn_refused) == (True, "connection_refused")
    assert retry_allowed("reader", conn_refused, 1, max_retries=2)[0] is True
    assert retry_allowed("reader", conn_refused, 3, max_retries=2)[0] is False
    assert retry_allowed("application", conn_refused, 1, max_retries=2)[0] is False
    assert retry_allowed(
        "application", conn_refused, 1, max_retries=2, has_idempotency_key=True
    )[0] is True

    read_timeout = TransportError(
        "read timeout", is_timeout=True, is_transient_transport=False, transport_reason="timeout_ambiguous_post"
    )
    assert retry_allowed("reader", read_timeout, 1)[0] is False

    connect_timeout = TransportError(
        "connect timeout",
        is_timeout=True,
        is_connect_timeout=True,
        is_transient_transport=True,
        transport_reason="connect_timeout",
    )
    assert retry_allowed("reader", connect_timeout, 1)[0] is True

    bad_req = TransportError("bad request", status_code=400)
    assert retry_allowed("reader", bad_req, 1)[0] is False


def test_reader_retries_transient_failures_and_preserves_attempts(tmp_path: Path) -> None:
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = [c for c in load_suite(REPO_ROOT / "examples" / "suite.jsonl") if c.case_id == "SF-001"]
    cases_by_id = {c.case_id: c for c in cases}
    tok = load_tokenizer("tiktoken:cl100k_base")

    from contextproof.config import load_config, resolve_env_refs

    cfg = load_config(REPO_ROOT / "examples" / "contextproof.yaml")
    cfg, _ = resolve_env_refs(
        cfg,
        env={
            "CONTEXTPROOF_BASE_URL": "https://mock.local/v1",
            "CONTEXTPROOF_MODEL": "mock-llm",
            "CONTEXTPROOF_API_KEY": "k",
            "CONTEXTPROOF_APP_URL": "https://app.mock.local/ask",
        },
    )
    cfg.experiment.lengths = [0.50]
    cfg.experiment.positions = [0.50]
    cfg.model.context_limit = 2048
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)

    attempts_seen = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts_seen["n"] += 1
        if attempts_seen["n"] == 1:
            raise httpx.ConnectError("Connection refused", request=request)
        if attempts_seen["n"] == 2:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.", request=request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "45"}}], "usage": {"prompt_tokens": 500, "completion_tokens": 2}},
        )

    target = OpenAICompatibleTarget(
        ModelConfig(base_url="https://mock.local/v1", model="mock-llm", context_limit=2048, max_retries=2),
        transport=httpx.MockTransport(handler),
    )
    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-retry-ok",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash="c",
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="mock-llm",
        tokenizer=tok.tokenizer_identity(),
        context_limit=2048,
        endpoint_identity=target.endpoint_identity(),
    )
    store.create_run(manifest, plan)
    results = execute_plan(
        plan=plan,
        manifest=manifest,
        cases_by_id=cases_by_id,
        corpus=corpus,
        tokenizer=tok,
        target=target,
        store=store,
        seed=1,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        max_retries=2,
        sleep_fn=lambda _: None,
    )
    assert len(results) == 1
    assert results[0].execution_error is None
    assert results[0].answer_grade is not None and results[0].answer_grade.passed is True

    attempts = store.load_attempts("run-retry-ok")
    assert len(attempts) == 3
    assert [a.attempt_number for a in attempts] == [1, 2, 3]
    assert attempts[0].retry_reason == "connection_refused"
    assert attempts[1].retry_reason == "server_disconnected"
    assert attempts[2].success is True


def test_reader_retry_exhaustion_produces_error_verdict(tmp_path: Path) -> None:
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = [c for c in load_suite(REPO_ROOT / "examples" / "suite.jsonl") if c.case_id == "SF-001"]
    cases_by_id = {c.case_id: c for c in cases}
    tok = load_tokenizer("tiktoken:cl100k_base")

    from contextproof.config import load_config, resolve_env_refs

    cfg = load_config(REPO_ROOT / "examples" / "contextproof.yaml")
    cfg, _ = resolve_env_refs(
        cfg,
        env={
            "CONTEXTPROOF_BASE_URL": "https://mock.local/v1",
            "CONTEXTPROOF_MODEL": "mock-llm",
            "CONTEXTPROOF_API_KEY": "k",
            "CONTEXTPROOF_APP_URL": "https://app.mock.local/ask",
        },
    )
    cfg.experiment.lengths = [0.50]
    cfg.experiment.positions = [0.50]
    cfg.model.context_limit = 2048
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)

    def always_crash(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused (server OOM)", request=request)

    target = OpenAICompatibleTarget(
        ModelConfig(base_url="https://mock.local/v1", model="mock-llm", context_limit=2048, max_retries=2),
        transport=httpx.MockTransport(always_crash),
    )
    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-oom",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash="c",
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="mock-llm",
        tokenizer=tok.tokenizer_identity(),
        context_limit=2048,
        endpoint_identity=target.endpoint_identity(),
    )
    store.create_run(manifest, plan)
    results = execute_plan(
        plan=plan,
        manifest=manifest,
        cases_by_id=cases_by_id,
        corpus=corpus,
        tokenizer=tok,
        target=target,
        store=store,
        seed=1,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        max_retries=2,
        sleep_fn=lambda _: None,
    )
    assert results[0].execution_error is not None
    assert "TransportError" in results[0].execution_error
    assert len(store.load_attempts("run-oom")) == 3

    metrics = aggregate_metrics(results, plan.total_requests)
    verdict = evaluate_policy(metrics, None, GateConfig())
    assert verdict.status == VerdictStatus.ERROR
    assert verdict.exit_code == 3


def test_http_target_blocks_dns_to_private_ips(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = ApplicationConfig(enabled=True, url="https://localhost/ask", allow_private_networks=False)
    with pytest.raises(SecurityError, match="local/metadata hostname"):
        _validate_target_url(cfg.url, cfg, resolve_dns=True)

    # Hostname resolving via DNS to metadata/private IP must be blocked
    def fake_getaddrinfo(_host: str, port: int, type: int = 0) -> list[tuple]:  # noqa: A002, ARG001
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    cfg_rebind = ApplicationConfig(
        enabled=True, url="https://rebind.attacker.example/ask", allow_private_networks=False
    )
    with pytest.raises(SecurityError, match="resolving to prohibited IP"):
        _validate_target_url(cfg_rebind.url, cfg_rebind, resolve_dns=True)

    # IPv4-mapped IPv6 loopback must also be blocked
    def fake_getaddrinfo_v6(_host: str, port: int, type: int = 0) -> list[tuple]:  # noqa: A002, ARG001
        return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::ffff:127.0.0.1", port, 0, 0))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo_v6)
    with pytest.raises(SecurityError, match="resolving to prohibited IP"):
        _validate_target_url(cfg_rebind.url, cfg_rebind, resolve_dns=True)

    # Explicitly allowing private networks permits localhost testing
    cfg_allowed = ApplicationConfig(enabled=True, url="http://127.0.0.1:8080/ask", allow_private_networks=True)
    _validate_target_url(cfg_allowed.url, cfg_allowed, resolve_dns=True)
