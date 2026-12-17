"""Tests for Phase 1 engine hardening, graders, security, migrations, and service layer."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

import httpx
import pytest

from contextproof.comparison.baseline import check_compatibility
from contextproof.config import ApplicationConfig, GateConfig, ModelConfig
from contextproof.errors import ConfigError, SecurityError, ValidationError
from contextproof.evaluation.answer import grade_answer, grade_format
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import CURRENT_DB_VERSION, RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import (
    AnswerContract,
    AnswerContractType,
    CaseStatus,
    FillerProfile,
    RunManifest,
    RunStatus,
    Severity,
    SourceDocument,
    TaskFamily,
    TestCase,
    TokenizerIdentity,
    VariantResult,
    VerdictStatus,
)
from contextproof.planning import build_run_plan
from contextproof.security import SecretRegistry, validate_url
from contextproof.suite import validate_case
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget
from contextproof.tokenization import load_tokenizer


def test_jsonschema_full_validation_rejects_type_mismatch() -> None:
    contract = AnswerContract(
        type=AnswerContractType.JSON_SCHEMA,
        json_schema={
            "type": "object",
            "required": ["count", "env"],
            "properties": {
                "count": {"type": "integer", "minimum": 1},
                "env": {"type": "string", "enum": ["prod", "staging"]},
            },
            "additionalProperties": False,
        },
    )
    assert grade_format('{"count": 3, "env": "prod"}', contract).passed is True
    bad_type = grade_format('{"count": "three", "env": "prod"}', contract)
    assert bad_type.passed is False
    assert "json_schema_invalid" in bad_type.reason
    bad_enum = grade_format('{"count": 3, "env": "dev"}', contract)
    assert bad_enum.passed is False


def test_strict_numeric_rejects_ambiguous_multi_number_prose() -> None:
    contract = AnswerContract(type=AnswerContractType.INTEGER, value=45)
    assert grade_answer("In 2026, not 45", contract, strict_numeric=True).passed is False
    assert grade_answer("45", contract, strict_numeric=True).passed is True


def test_gate_require_evidence_ids_triggers_inconclusive() -> None:
    case = TestCase(
        case_id="RAG-1",
        task_family=TaskFamily.SINGLE_FACT,
        question="q",
        answerable=True,
        answer_contract=AnswerContract(type=AnswerContractType.INTEGER, value=45),
        required_evidence_ids=["e1"],
        source_ids=["s1"],
    )
    res = VariantResult(
        run_id="r1",
        variant_key="RAG-1::len=0.50::pos=0.50::fill=neutral",
        case_id="RAG-1",
        task_family=TaskFamily.SINGLE_FACT,
        severity=Severity.HIGH,
        gold_contract_hash="g1",
        target_tokens=256,
        actual_context_tokens=200,
        local_total_input_tokens=250,
        length_ratio=0.5,
        requested_position=0.5,
        filler_profile=FillerProfile.NEUTRAL,
        raw_answer="45",
        returned_evidence_ids=None,
        timestamp="2026-12-17T00:00:00Z",
    )
    grade_results([res], {"RAG-1": case})
    metrics = aggregate_metrics([res], total_planned=1)
    assert metrics.unavailable_evidence_count == 1
    verdict = evaluate_policy(metrics, None, GateConfig(require_evidence_ids=True))
    assert verdict.status == VerdictStatus.INCONCLUSIVE
    assert "EVIDENCE_UNAVAILABLE" in verdict.reason_codes


def test_draft_case_blocked_unless_approved() -> None:
    corpus = {
        "s1": SourceDocument(
            source_id="s1",
            title="t",
            content="abc",
            content_hash="h1",
            evidence_blocks={"e1": "abc"},
        )
    }
    draft_case = TestCase(
        case_id="D-1",
        task_family=TaskFamily.SINGLE_FACT,
        question="q",
        answerable=True,
        answer_contract=AnswerContract(type=AnswerContractType.STRING_EXACT, value="abc"),
        required_evidence_ids=["e1"],
        source_ids=["s1"],
        status=CaseStatus.DRAFT,
    )
    errs = validate_case(draft_case, corpus)
    assert any("draft" in e for e in errs)
    assert validate_case(draft_case, corpus, allow_drafts=True) == []


def test_secret_registry_scrubs_literal_secrets_and_openai_ssrf() -> None:
    reg = SecretRegistry(["super-secret-token-xyz"])
    scrubbed = reg.scrub_text("Error calling https://api.x?key=super-secret-token-xyz Bearer abcdef123")
    assert scrubbed is not None
    assert "super-secret-token-xyz" not in scrubbed
    assert "abcdef123" not in scrubbed

    with pytest.raises(SecurityError):
        validate_url("http://169.254.169.254/latest", allow_private_networks=False, allow_loopback=True)
    assert validate_url("http://127.0.0.1:11434/v1", allow_private_networks=False, allow_loopback=True) == ["127.0.0.1"]

    with pytest.raises(SecurityError):
        OpenAICompatibleTarget(
            ModelConfig(
                base_url="http://10.0.0.5:8000/v1",
                model="m",
                allow_private_networks=False,
            )
        )


def test_http_app_headers_and_ast_template_preserving_quotes(tmp_path: Path) -> None:
    tpl = tmp_path / "tpl.json"
    tpl.write_text('{"q": "{{question}}", "ctx": "{{context}}", "meta": {"n": 1}}', encoding="utf-8")
    captured: dict[str, object] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        captured["auth"] = req.headers.get("Authorization")
        captured["custom"] = req.headers.get("X-Env")
        captured["body"] = json.loads(req.content.decode("utf-8"))
        return httpx.Response(200, json={"answer": "ok", "sources": ["e1"]})

    cfg = ApplicationConfig(
        enabled=True,
        url="https://app.example.com/ask",
        request_template="tpl.json",
        headers={"X-Env": "staging"},
        auth_bearer_env="TEST_APP_BEARER",
        accepts_injected_context=True,
    )
    import os

    os.environ["TEST_APP_BEARER"] = "tok-9999"
    try:
        target = HttpApplicationTarget(cfg, base_dir=tmp_path, transport=httpx.MockTransport(handler))
        from contextproof.targets.base import TargetRequest

        res = target.complete(
            TargetRequest(
                variant_key="k1",
                case_id="c1",
                question='Say "hello\\world"',
                system_prompt="",
                user_prompt="",
                rendered_context="ctx",
            )
        )
        assert res.answer_text == "ok"
        assert captured["auth"] == "Bearer tok-9999"
        assert captured["custom"] == "staging"
        assert captured["body"]["q"] == 'Say "hello\\world"'  # type: ignore[index]
        assert captured["body"]["meta"] == {"n": 1}  # type: ignore[index]
    finally:
        os.environ.pop("TEST_APP_BEARER", None)


def test_sqlite_migration_v1_to_v2_and_stale_interrupt(tmp_path: Path) -> None:
    db_file = tmp_path / "artifacts" / "contextproof.db"
    db_file.parent.mkdir(parents=True)
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            """
            CREATE TABLE runs (
                run_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                status TEXT NOT NULL,
                model_id TEXT NOT NULL,
                config_hash TEXT NOT NULL,
                suite_hash TEXT NOT NULL,
                run_dir TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "INSERT INTO runs VALUES ('old-run','2026-01-01T00:00:00Z',NULL,'running','m','c','s','old-run')"
        )
    store = RunStore(tmp_path / "artifacts")
    with sqlite3.connect(store.db_path) as conn:
        ver = conn.execute("PRAGMA user_version").fetchone()[0]
        assert ver == CURRENT_DB_VERSION
        cols = {r[1] for r in conn.execute("PRAGMA table_info(runs)").fetchall()}
        assert {"execution_mode", "profile_name", "served_model", "run_dir_rel", "updated_at"} <= cols

    interrupted = store.mark_interrupted_stale_runs()
    assert interrupted == ["old-run"]
    runs = store.list_runs()
    assert runs[0]["status"] == "interrupted"


def test_baseline_runtime_drift_detected() -> None:
    tok = TokenizerIdentity(backend="tiktoken", name="cl100k_base")
    base = RunManifest(
        run_id="b1",
        created_at="2026-12-17T00:00:00Z",
        status=RunStatus.COMPLETED,
        config_hash="c1",
        suite_hash="s1",
        corpus_hash="co1",
        model_id="hermes-agent",
        model_revision="rev1",
        tokenizer=tok,
        endpoint_identity="ep1",
        served_provider="openai",
        served_model="gpt-a",
    )
    cand = base.model_copy(update={"run_id": "c1", "served_provider": "anthropic", "served_model": "claude-b"})
    ok, reasons = check_compatibility(base, cand)
    assert ok is False
    assert any("RUNTIME_MODEL_DRIFT" in r for r in reasons)

    ok_allowed, _ = check_compatibility(base, cand, expected_changes=["runtime"])
    assert ok_allowed is True


def test_concurrent_execution_multi_trial_and_cancel(tmp_path: Path) -> None:
    corpus = {
        "s1": SourceDocument(
            source_id="s1",
            title="t",
            content="Timeout is 45 seconds.",
            content_hash="h1",
            evidence_blocks={"e1": "Timeout is 45 seconds."},
        )
    }
    cases = [
        TestCase(
            case_id="SF-1",
            task_family=TaskFamily.SINGLE_FACT,
            question="What is timeout?",
            answerable=True,
            answer_contract=AnswerContract(type=AnswerContractType.INTEGER, value=45),
            required_evidence_ids=["e1"],
            source_ids=["s1"],
        )
    ]
    from contextproof.config import ContextProofConfig, ExperimentConfig, ProjectConfig, SuiteConfig

    cfg = ContextProofConfig(
        project=ProjectConfig(name="p"),
        suite=SuiteConfig(path="s.jsonl", corpus_dir="c"),
        model=ModelConfig(base_url="https://mock.local/v1", model="m", context_limit=2048),
        experiment=ExperimentConfig(
            lengths=[0.50], positions=[0.10, 0.90], fillers=[FillerProfile.NEUTRAL], concurrency=2, trials_per_variant=2
        ),
    )
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)
    assert plan.total_requests == 4

    lock = threading.Lock()
    call_idx = {"n": 0}

    def handler(_req: httpx.Request) -> httpx.Response:
        with lock:
            call_idx["n"] += 1
            n = call_idx["n"]
        ans = "45" if n != 2 else "40"
        return httpx.Response(200, json={"choices": [{"message": {"content": ans}}]})

    target = OpenAICompatibleTarget(cfg.model, transport=httpx.MockTransport(handler))
    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="r-conc",
        created_at="2026-12-17T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash="ch",
        suite_hash="sh",
        corpus_hash="coh",
        model_id="m",
        tokenizer=tok.tokenizer_identity(),
        endpoint_identity="ep",
    )
    store.create_run(manifest, plan)
    results = execute_plan(
        plan,
        manifest,
        {"SF-1": cases[0]},
        corpus,
        tok,
        target,
        store,
        seed=1,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        concurrency=2,
    )
    assert len(results) == 4
    metrics = aggregate_metrics(results, plan.total_requests)
    assert metrics.pass_at_k_rate is not None
    assert metrics.flake_rate is not None
    assert metrics.flake_rate.numerator == 1

    # Verify cancel_event stops immediately
    cancel = threading.Event()
    cancel.set()
    try:
        res_cancel = execute_plan(
            plan,
            manifest,
            {"SF-1": cases[0]},
            corpus,
            tok,
            target,
            store,
            seed=1,
            max_tokens=256,
            temperature=0.0,
            top_p=1.0,
            concurrency=1,
            cancel_event=cancel,
        )
        assert res_cancel == []
    except ValidationError:
        pass
    except ConfigError:
        pass
