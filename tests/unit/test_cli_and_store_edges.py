"""Unit tests for RunStore path resolution, secret redaction, and report/compare CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from contextproof.cli import app
from contextproof.comparison.baseline import save_baseline
from contextproof.config import load_config
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.errors import StorageError
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.store import RunStore, redact_secrets
from contextproof.models import (
    FillerProfile,
    RunManifest,
    RunStatus,
    VariantResult,
)
from contextproof.planning import build_run_plan
from contextproof.suite import hash_gold_contract, hash_suite, load_suite
from contextproof.tokenization import load_tokenizer


def test_redact_secrets_nested() -> None:
    payload = {
        "Authorization": "Bearer abc",
        "nested": [{"api_key": "secret1", "safe": "ok"}],
    }
    redacted = redact_secrets(payload)
    assert redacted["Authorization"] == "***REDACTED***"
    assert redacted["nested"][0]["api_key"] == "***REDACTED***"
    assert redacted["nested"][0]["safe"] == "ok"


def test_store_load_variants_and_cli_report_and_compare(tmp_path: Path) -> None:
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.json").write_text(
        json.dumps([{"source_id": "s1", "content": "45", "evidence_blocks": {"e1": "45"}}]),
        encoding="utf-8",
    )
    (tmp_path / "suite.jsonl").write_text(
        json.dumps(
            {
                "case_id": "SF-1",
                "task_family": "single_fact",
                "question": "q?",
                "answerable": True,
                "answer_contract": {"type": "integer", "value": 45},
                "required_evidence_ids": ["e1"],
                "source_ids": ["s1"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    cfg_path = tmp_path / "contextproof.yaml"
    cfg_path.write_text(
        "project:\n  name: store-test\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: https://mock.local/v1\n  model: m\n  context_limit: 2048\n"
        "experiment:\n  profile: pr-smoke\n  lengths: [0.50]\n  positions: [0.50]\n  fillers: [neutral]\n"
        "report:\n  output_dir: ./artifacts\n",
        encoding="utf-8",
    )

    cfg = load_config(cfg_path)
    corpus = load_source_manifest(tmp_path / "corpus")
    cases = load_suite(tmp_path / "suite.jsonl")
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)

    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-s1",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash=plan.config_hash,
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="m",
        tokenizer=tok.tokenizer_identity(),
        context_limit=2048,
        endpoint_identity="mock",
    )
    rdir = store.create_run(manifest, plan)
    res = VariantResult(
        run_id="run-s1",
        variant_key=plan.variants[0].variant_key,
        case_id="SF-1",
        task_family=cases[0].task_family,
        severity=cases[0].severity,
        gold_contract_hash=hash_gold_contract(cases[0]),
        target_tokens=plan.variants[0].target_tokens,
        actual_context_tokens=900,
        local_total_input_tokens=940,
        length_ratio=0.50,
        requested_position=0.50,
        filler_profile=FillerProfile.NEUTRAL,
        raw_answer="45",
        latency_ms=10.0,
        timestamp="2026-12-16T00:00:01Z",
    )
    grade_results([res], {"SF-1": cases[0]})
    store.write_results_atomic("run-s1", [res])
    metrics = aggregate_metrics([res], plan.total_requests, model_context_limit=2048)
    store.finalize_run(manifest, RunStatus.COMPLETED, metrics=metrics)

    assert store.load_run(rdir)[0].run_id == "run-s1"
    assert store.load_run(rdir / "manifest.json")[0].run_id == "run-s1"
    assert store.load_run(tmp_path / "artifacts" / "latest.json")[0].run_id == "run-s1"
    listed = store.list_runs()
    assert listed[0]["result_count"] == 1
    assert listed[0]["passed_count"] == 1
    assert listed[0]["error_count"] == 0
    with store._connect() as conn:
        idx_names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
    assert {"idx_runs_created_at", "idx_runs_status", "idx_results_case_id"}.issubset(idx_names)
    with pytest.raises(StorageError):
        store.load_run("missing-run")

    base_path = save_baseline(tmp_path / "baselines" / "main.json", manifest, metrics, [res])

    runner = CliRunner()
    for fmt in ("html", "json", "junit"):
        out_r = runner.invoke(
            app,
            ["report", "--run", str(rdir), "--format", fmt, "--config", str(cfg_path)],
        )
        assert out_r.exit_code == 0

    bad_fmt = runner.invoke(
        app,
        ["report", "--run", str(rdir), "--format", "pdf", "--config", str(cfg_path)],
    )
    assert bad_fmt.exit_code == 3

    cmp_ok = runner.invoke(
        app,
        ["compare", "--baseline", str(base_path), "--candidate", str(rdir), "--config", str(cfg_path)],
    )
    assert cmp_ok.exit_code == 0
    assert "Verdict: PASS" in cmp_ok.stdout
