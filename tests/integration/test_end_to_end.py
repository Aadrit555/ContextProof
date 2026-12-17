"""Integration tests with httpx.MockTransport and Typer CliRunner."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
from typer.testing import CliRunner

from contextproof.cli import app
from contextproof.comparison.baseline import load_baseline, save_baseline
from contextproof.comparison.paired import calculate_deltas
from contextproof.config import (
    ApplicationConfig,
    GateConfig,
    ModelConfig,
    load_config,
    resolve_env_refs,
)
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import RunManifest, RunStatus, VerdictStatus
from contextproof.planning import build_run_plan
from contextproof.reporting.html_report import write_html_report
from contextproof.reporting.json_report import write_json_report
from contextproof.reporting.junit import write_junit_report
from contextproof.suite import hash_suite, load_suite
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget
from contextproof.tokenization import load_tokenizer

REPO_ROOT = Path(__file__).resolve().parents[2]


def _answer_for_prompt(prompt: str) -> str:
    if "synchronous REST routes" in prompt:
        return "45"
    if "cryptographic identities" in prompt:
        return "30"
    if "ledger-reconciler" in prompt:
        return "Priya Nair"
    if "Elena Rostova" in prompt or "production-canary" in prompt:
        if "Elena Rostova" in prompt:
            return "Elena Rostova"
        return "insufficient evidence"
    if "current runbook" in prompt:
        return "ap-south-1"
    if "TLS protocol" in prompt:
        return "TLS 1.3"
    if "annual maintenance budget" in prompt:
        return "insufficient evidence"
    return "insufficient evidence"


def test_end_to_end_reader_mock_transport_and_reports(tmp_path: Path) -> None:
    cfg = load_config(REPO_ROOT / "examples" / "contextproof.yaml")
    cfg, _ = resolve_env_refs(
        cfg,
        strict=True,
        env={
            "CONTEXTPROOF_BASE_URL": "https://mock.local/v1",
            "CONTEXTPROOF_MODEL": "mock-llm",
            "CONTEXTPROOF_API_KEY": "test-secret",
            "CONTEXTPROOF_APP_URL": "https://app.mock.local/ask",
        },
    )
    cfg.model.context_limit = 2048
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = load_suite(REPO_ROOT / "examples" / "suite.jsonl")
    cases_by_id = {c.case_id: c for c in cases}
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), profile_override="pr-smoke")

    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        # Simulate one 429 rate-limit retry on first call
        if calls["count"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0.01"}, json={"error": "rate limit"})
        body = json.loads(request.content.decode("utf-8"))
        user_msg = body["messages"][1]["content"]
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": _answer_for_prompt(user_msg)}}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 8},
            },
        )

    target = OpenAICompatibleTarget(
        ModelConfig(
            base_url="https://mock.local/v1",
            model="mock-llm",
            context_limit=2048,
        ),
        transport=httpx.MockTransport(handler),
    )
    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-e2e-1",
        created_at="2026-12-15T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash="c1",
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="mock-llm",
        tokenizer=tok.tokenizer_identity(),
        endpoint_identity=target.endpoint_identity(),
    )
    rdir = store.create_run(manifest, plan)
    results = execute_plan(
        plan=plan,
        manifest=manifest,
        cases_by_id=cases_by_id,
        corpus=corpus,
        tokenizer=tok,
        target=target,
        store=store,
        seed=cfg.experiment.seed,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        sleep_fn=lambda _: None,
    )
    grade_results(results, cases_by_id)
    metrics = aggregate_metrics(results, plan.total_requests)
    verdict = evaluate_policy(metrics, None, GateConfig())
    store.finalize_run(manifest, RunStatus.COMPLETED, metrics=metrics, verdict=verdict)

    assert verdict.status == VerdictStatus.PASS
    assert metrics.answer_accuracy.value == 1.0
    assert calls["count"] == plan.total_requests + 1  # 1 retry

    json_p = write_json_report(rdir / "summary.json", manifest, metrics, verdict, results)
    html_p = write_html_report(rdir / "report.html", manifest, plan, metrics, verdict, results)
    junit_p = write_junit_report(rdir / "junit.xml", manifest, results, verdict)
    assert json_p.exists() and html_p.exists() and junit_p.exists()
    root = ET.fromstring(junit_p.read_text(encoding="utf-8"))
    assert int(root.attrib["tests"]) == len(results)
    assert int(root.attrib["failures"]) == 0

    # Save baseline and verify deliberate regression blocks
    bpath = save_baseline(tmp_path / "base.json", manifest, metrics, results)
    base_art = load_baseline(bpath)
    regressed_results = [r.model_copy(deep=True) for r in results]
    regressed_results[0].raw_answer = "WRONG_ANSWER"
    grade_results(regressed_results, cases_by_id)
    reg_metrics = aggregate_metrics(regressed_results, plan.total_requests)
    comp = calculate_deltas(base_art, manifest, reg_metrics, regressed_results)
    v_reg = evaluate_policy(reg_metrics, comp, GateConfig(), baseline_expected=True)
    assert v_reg.status == VerdictStatus.BLOCK
    assert v_reg.exit_code == 1


def test_http_application_target_extracts_evidence(tmp_path: Path) -> None:
    def app_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"answer": "45", "sources": ["gw-timeout"], "retrieved": ["gw-timeout"]},
        )

    app_cfg = ApplicationConfig(
        enabled=True,
        url="https://app.example.com/ask",
        allowed_hosts=["app.example.com"],
        retrieved_ids_json_pointer="/retrieved",
        accepts_injected_context=True,
    )
    target = HttpApplicationTarget(app_cfg, transport=httpx.MockTransport(app_handler))
    from contextproof.targets.base import TargetRequest

    resp = target.complete(
        TargetRequest(
            variant_key="v1",
            case_id="SF-001",
            question="timeout?",
            system_prompt="sys",
            user_prompt="usr",
            rendered_context="ctx",
        )
    )
    assert resp.answer_text == "45"
    assert resp.evidence_ids == ["gw-timeout"]
    assert resp.retrieved_ids == ["gw-timeout"]

    # Also verify retrieved_ids + redact_raw_responses end-to-end in execute_plan
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = load_suite(REPO_ROOT / "examples" / "suite.jsonl")
    cases_by_id = {c.case_id: c for c in cases}
    tok = load_tokenizer("tiktoken:cl100k_base")
    cfg = load_config(REPO_ROOT / "examples" / "contextproof.yaml")
    cfg.model.context_limit = 2048
    plan = build_run_plan(cfg, [cases_by_id["SF-001"]], corpus, tok.tokenizer_identity(), profile_override="pr-smoke")
    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-app-redact",
        created_at="2026-12-15T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash="c1",
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="app",
        tokenizer=tok.tokenizer_identity(),
        endpoint_identity=target.endpoint_identity(),
        target_mode="application",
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
        seed=20261215,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        redact_raw_responses=True,
    )
    assert all(r.raw_answer == "[REDACTED]" for r in results)
    assert all(r.answer_grade is not None and r.answer_grade.passed for r in results)
    assert all(r.retrieved_evidence_ids == ["gw-timeout"] for r in results)
    metrics = aggregate_metrics(results, plan.total_requests)
    assert metrics.answer_accuracy.value == 1.0
    assert metrics.retrieval_recall == 1.0


def test_cli_baseline_save_matches_comparison_path(tmp_path: Path) -> None:
    runner = CliRunner()
    proj = tmp_path / "proj"
    cfg_dir = proj / "examples"
    cfg_dir.mkdir(parents=True)
    (cfg_dir / "corpus").mkdir()
    (cfg_dir / "corpus" / "manifest.json").write_text(
        '[{"source_id": "s1", "content": "45", "evidence_blocks": {"e1": "45"}}]',
        encoding="utf-8",
    )
    (cfg_dir / "suite.jsonl").write_text(
        '{"case_id":"SF-1","task_family":"single_fact","question":"q","answerable":true,'
        '"answer_contract":{"type":"integer","value":45},'
        '"required_evidence_ids":["e1"],"source_ids":["s1"]}\n',
        encoding="utf-8",
    )
    cfg_path = cfg_dir / "contextproof.yaml"
    cfg_path.write_text(
        "project:\n  name: p\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: http://x\n  model: m\n"
        "comparison:\n  baseline_path: ../baselines/main.json\n"
        "report:\n  output_dir: ../artifacts\n",
        encoding="utf-8",
    )
    # Seed a completed run in artifacts/
    corpus = load_source_manifest(cfg_dir / "corpus")
    cases = load_suite(cfg_dir / "suite.jsonl")
    tok = load_tokenizer("tiktoken:cl100k_base")
    cfg = load_config(cfg_path)
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity())
    store = RunStore(proj / "artifacts")
    manifest = RunManifest(
        run_id="run-1",
        created_at="2026-12-15T00:00:00Z",
        status=RunStatus.COMPLETED,
        config_hash="c",
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="m",
        tokenizer=tok.tokenizer_identity(),
        endpoint_identity="mock",
    )
    store.create_run(manifest, plan)
    store.finalize_run(manifest, RunStatus.COMPLETED)

    res = runner.invoke(app, ["baseline", "save", "--name", "main", "--config", str(cfg_path)])
    assert res.exit_code == 0
    assert (proj / "baselines" / "main.json").exists()


def test_cli_init_validate_plan_doctor(tmp_path: Path) -> None:
    runner = CliRunner()
    proj = tmp_path / "proj"
    res_init = runner.invoke(app, ["init", "--dir", str(proj)])
    assert res_init.exit_code == 0

    cfg_path = proj / "contextproof.yaml"
    res_val = runner.invoke(app, ["validate", "--config", str(cfg_path)])
    assert res_val.exit_code == 0
    assert "Valid: 1 cases" in res_val.stdout

    res_plan = runner.invoke(app, ["plan", "--profile", "pr-smoke", "--config", str(cfg_path)])
    assert res_plan.exit_code == 0
    assert "Planned requests: 6" in res_plan.stdout

    res_doc = runner.invoke(app, ["doctor", "--config", str(cfg_path)])
    assert res_doc.exit_code == 0
    assert "[OK] Tokenizer:" in res_doc.stdout
