"""Integration tests for `contextproof run --resume-failed` recovery and safety."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from typer.testing import CliRunner

from contextproof.cli import app
from contextproof.config import load_config, resolve_env_refs
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import RunManifest, RunStatus, VerdictStatus
from contextproof.planning import build_run_plan
from contextproof.suite import hash_suite, load_suite
from contextproof.targets.openai_compatible import OpenAICompatibleTarget
from contextproof.tokenization import load_tokenizer


def _setup_mini_project(tmp_path: Path) -> Path:
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.json").write_text(
        json.dumps(
            [
                {
                    "source_id": "s1",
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
        "project:\n  name: resume-test\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: https://mock.local/v1\n  model: mock-llm\n  context_limit: 2048\n"
        "  max_retries: 0\n"
        "experiment:\n  profile: pr-smoke\n  lengths: [0.50]\n  positions: [0.10, 0.50, 0.90]\n  fillers: [neutral]\n"
        "report:\n  output_dir: ./artifacts\n",
        encoding="utf-8",
    )
    return cfg_path


def test_resume_failed_skips_completed_and_avoids_duplicates(tmp_path: Path) -> None:
    cfg_path = _setup_mini_project(tmp_path)
    cfg = load_config(cfg_path)
    cfg, _ = resolve_env_refs(cfg, env={})
    corpus = load_source_manifest(tmp_path / "corpus")
    cases = load_suite(tmp_path / "suite.jsonl")
    cases_by_id = {c.case_id: c for c in cases}
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)
    assert plan.total_requests == 3

    call_log: list[str] = []

    def partial_fail_handler(request: httpx.Request) -> httpx.Response:
        call_log.append("call")
        # Fail the 2nd variant (pos=0.50), succeed on 1st and 3rd
        if len(call_log) == 2:
            raise httpx.ConnectError("Connection refused (server died)", request=request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "45"}}], "usage": {"prompt_tokens": 500, "completion_tokens": 2}},
        )

    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-partial-1",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.RUNNING,
        config_hash=plan.config_hash,
        suite_hash=plan.suite_hash,
        corpus_hash=plan.corpus_hash,
        model_id=cfg.model.model,
        tokenizer=tok.tokenizer_identity(),
        context_limit=cfg.model.context_limit,
        endpoint_identity="openai-compatible:https://mock.local/v1:mock-llm",
        generation_params=cfg.model.generation.model_dump(),
        target_mode="reader",
    )
    store.create_run(manifest, plan)

    t1 = OpenAICompatibleTarget(cfg.model, transport=httpx.MockTransport(partial_fail_handler))
    res1 = execute_plan(
        plan=plan,
        manifest=manifest,
        cases_by_id=cases_by_id,
        corpus=corpus,
        tokenizer=tok,
        target=t1,
        store=store,
        seed=cfg.experiment.seed,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        max_retries=0,
    )
    m1 = aggregate_metrics(res1, plan.total_requests, model_context_limit=plan.model_context_limit)
    v1 = evaluate_policy(m1, None, cfg.gate)
    assert v1.status == VerdictStatus.ERROR
    assert m1.total_completed == 2
    assert m1.total_errors == 1
    store.finalize_run(manifest, RunStatus.FAILED, metrics=m1, verdict=v1)

    # Simulate an interrupted duplicate write in results.jsonl before resuming
    rdir = store.run_dir("run-partial-1")
    with (rdir / "results.jsonl").open("a", encoding="utf-8") as f:
        f.write(res1[0].model_dump_json() + "\n")

    # Resume using a healthy server; only the 1 failed variant must be called
    loaded_manifest, loaded_plan, loaded_results = store.load_run(store.output_dir / "latest.json")
    assert len(loaded_results) == 3  # deduplicated

    resumed_calls = {"n": 0}

    def healthy_handler(request: httpx.Request) -> httpx.Response:
        resumed_calls["n"] += 1
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "45"}}], "usage": {"prompt_tokens": 500, "completion_tokens": 2}},
        )

    t2 = OpenAICompatibleTarget(cfg.model, transport=httpx.MockTransport(healthy_handler))
    attempts = store.load_attempts("run-partial-1")
    offsets: dict[str, int] = {}
    for a in attempts:
        offsets[a.variant_key] = max(offsets.get(a.variant_key, 0), a.attempt_number)

    res2 = execute_plan(
        plan=loaded_plan,
        manifest=loaded_manifest,
        cases_by_id=cases_by_id,
        corpus=corpus,
        tokenizer=tok,
        target=t2,
        store=store,
        seed=cfg.experiment.seed,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        max_retries=0,
        existing_results=loaded_results,
        initial_attempt_offsets=offsets,
    )
    assert resumed_calls["n"] == 1
    assert len(res2) == 3
    grade_results(res2, cases_by_id)
    m2 = aggregate_metrics(res2, loaded_plan.total_requests, model_context_limit=loaded_plan.model_context_limit)
    v2 = evaluate_policy(m2, None, cfg.gate)
    assert v2.status == VerdictStatus.PASS
    assert m2.coverage_ratio == 1.0
    store.finalize_run(loaded_manifest, RunStatus.COMPLETED, metrics=m2, verdict=v2)

    all_attempts = store.load_attempts("run-partial-1")
    assert len(all_attempts) == 4  # 3 original + 1 resumed
    resumed_att = all_attempts[-1]
    assert resumed_att.variant_key == res1[1].variant_key
    assert resumed_att.attempt_number == 2
    assert resumed_att.success is True

    # Repeating resume after completion must make ZERO requests and keep 3 unique results
    res3 = execute_plan(
        plan=loaded_plan,
        manifest=loaded_manifest,
        cases_by_id=cases_by_id,
        corpus=corpus,
        tokenizer=tok,
        target=t2,
        store=store,
        seed=cfg.experiment.seed,
        max_tokens=256,
        temperature=0.0,
        top_p=1.0,
        existing_results=res2,
        initial_attempt_offsets=offsets,
    )
    assert resumed_calls["n"] == 1  # unchanged!
    assert len(res3) == 3
    assert len((rdir / "results.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_cli_resume_failed_rejects_incompatible_config(tmp_path: Path) -> None:
    cfg_path = _setup_mini_project(tmp_path)
    cfg = load_config(cfg_path)
    corpus = load_source_manifest(tmp_path / "corpus")
    cases = load_suite(tmp_path / "suite.jsonl")
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(cfg, cases, corpus, tok.tokenizer_identity(), tokenizer=tok)

    store = RunStore(tmp_path / "artifacts")
    manifest = RunManifest(
        run_id="run-compat-check",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.FAILED,
        config_hash="different_config_hash",
        suite_hash=hash_suite(cases),
        corpus_hash=hash_sources(corpus),
        model_id="mock-llm",
        tokenizer=tok.tokenizer_identity(),
        context_limit=2048,
        endpoint_identity="mock",
        target_mode="reader",
    )
    store.create_run(manifest, plan)
    store.finalize_run(manifest, RunStatus.FAILED)

    runner = CliRunner()
    res = runner.invoke(app, ["run", "--resume-failed", "--config", str(cfg_path)])
    assert res.exit_code == 3
    assert "Resume incompatible" in res.stderr or "Resume incompatible" in res.output


def test_cli_run_resume_failed_end_to_end(tmp_path: Path, monkeypatch) -> None:
    cfg_path = _setup_mini_project(tmp_path)
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 2:
            raise httpx.ConnectError("Connection refused", request=request)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "45"}}],
                "usage": {"prompt_tokens": 520, "completion_tokens": 3},
            },
        )

    transport = httpx.MockTransport(handler)
    orig_init = OpenAICompatibleTarget.__init__

    def patched_init(self, config, *, transport=None):
        orig_init(self, config, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(OpenAICompatibleTarget, "__init__", patched_init)
    _ = transport  # keep linter happy

    runner = CliRunner()
    res1 = runner.invoke(app, ["run", "--config", str(cfg_path)])
    assert res1.exit_code == 3
    assert "Verdict: ERROR" in res1.stdout
    assert calls["n"] == 3

    res2 = runner.invoke(app, ["run", "--resume-failed", "--config", str(cfg_path)])
    assert res2.exit_code == 0
    assert "2 completed skipped, 1 failed/missing to execute" in res2.stdout
    assert "Verdict: PASS" in res2.stdout
    assert calls["n"] == 4

    latest_ptr = json.loads((tmp_path / "artifacts" / "latest.json").read_text(encoding="utf-8"))
    rdir = Path(latest_ptr["run_dir"])
    assert (rdir / "summary.json").exists()
    assert (rdir / "report.html").exists()
    assert (rdir / "junit.xml").exists()
    summary = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
    assert summary["metrics"]["total_server_input_tokens"] == 1560
    assert summary["metrics"]["total_local_input_tokens"] != 1560  # estimates preserved separately
