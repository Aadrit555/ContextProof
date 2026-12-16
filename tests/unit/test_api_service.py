"""Tests for ContextProofService and local HTTP API."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import httpx

from contextproof.api import ContextProofService, run_server
from contextproof.config import load_config
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import (
    FillerProfile,
    RunManifest,
    RunStatus,
    VariantResult,
)
from contextproof.planning import build_run_plan
from contextproof.suite import hash_gold_contract, hash_suite, load_suite
from contextproof.tokenization import load_tokenizer


def _seed_project(tmp_path: Path) -> Path:
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.json").write_text(
        json.dumps(
            [
                {
                    "source_id": "s1",
                    "title": "Gateway Policy",
                    "content": "Timeout is 45 seconds.",
                    "evidence_blocks": {"e1": "Timeout is 45 seconds."},
                }
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "suite.jsonl").write_text(
        json.dumps(
            {
                "case_id": "SF-1",
                "task_family": "single_fact",
                "question": "What is the timeout?",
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
        "project:\n  name: api-test\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: https://mock.local/v1\n  model: mock-llm\n  context_limit: 2048\n"
        "experiment:\n  profile: pr-smoke\n  lengths: [0.50]\n  positions: [0.50]\n  fillers: [neutral]\n"
        "comparison:\n  baseline_path: ./baselines/main.json\n"
        "report:\n  output_dir: ./artifacts\n",
        encoding="utf-8",
    )
    return cfg_path


def test_api_service_full_lifecycle(tmp_path: Path) -> None:
    cfg_path = _seed_project(tmp_path)
    cfg = load_config(cfg_path)
    corpus = load_source_manifest(tmp_path / "corpus")
    cases = load_suite(tmp_path / "suite.jsonl")
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)

    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-api-1",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash=plan.config_hash,
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="mock-llm",
        tokenizer=tok.tokenizer_identity(),
        context_limit=2048,
        endpoint_identity="mock",
    )
    store.create_run(manifest, plan)
    res = VariantResult(
        run_id="run-api-1",
        variant_key=plan.variants[0].variant_key,
        case_id="SF-1",
        task_family=cases[0].task_family,
        severity=cases[0].severity,
        gold_contract_hash=hash_gold_contract(cases[0]),
        target_tokens=plan.variants[0].target_tokens,
        actual_context_tokens=900,
        local_total_input_tokens=950,
        length_ratio=0.50,
        requested_position=0.50,
        filler_profile=FillerProfile.NEUTRAL,
        raw_answer="45",
        latency_ms=25.0,
        timestamp="2026-12-16T00:00:01Z",
    )
    grade_results([res], {"SF-1": cases[0]})
    store.write_results_atomic("run-api-1", [res])
    metrics = aggregate_metrics([res], plan.total_requests, model_context_limit=2048)
    verdict = evaluate_policy(metrics, None, cfg.gate)
    store.finalize_run(manifest, RunStatus.COMPLETED, metrics=metrics, verdict=verdict)

    svc = ContextProofService(cfg_path)
    assert svc.health()["suite_count"] == 1
    assert len(svc.list_runs()["runs"]) == 1
    detail = svc.get_run("run-api-1")
    assert detail["verdict"]["status"] == "PASS"

    plan_res = svc.plan_run({"token_safety_margin": 0.1})
    assert plan_res["plan"]["token_safety_margin"] == 0.1
    assert plan_res["plan"]["effective_estimated_input_tokens"] > plan_res["plan"]["estimated_input_tokens"]

    assert len(svc.get_suites()["cases"]) == 1
    svc.create_baseline({"name": "main", "run_id": "run-api-1"})
    assert len(svc.list_baselines()["baselines"]) == 1
    comp = svc.compare_runs({"baseline": "main", "run_id": "run-api-1"})
    assert comp["verdict"]["status"] == "PASS"

    assert svc.validate_targets({"probe": False})["valid"] is True
    assert svc.get_settings()["config"]["project"]["name"] == "api-test"


def test_http_server_endpoints(tmp_path: Path) -> None:
    cfg_path = _seed_project(tmp_path)
    server = run_server(cfg_path, host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        r = httpx.get(f"{base}/api/health", timeout=5.0)
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        r_plan = httpx.post(f"{base}/api/plan", json={"token_safety_margin": 0.08}, timeout=5.0)
        assert r_plan.status_code == 200
        assert r_plan.json()["plan"]["token_safety_margin"] == 0.08
    finally:
        server.shutdown()
        server.server_close()
