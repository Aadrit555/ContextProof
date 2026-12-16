"""Unit tests for token estimation safety margin, boundaries, and reporting."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from contextproof.cli import app
from contextproof.config import ModelConfig, load_config, resolve_env_refs
from contextproof.context.builder import build_context
from contextproof.corpus import load_source_manifest
from contextproof.errors import ContextBuildError
from contextproof.models import FillerProfile
from contextproof.planning import build_run_plan
from contextproof.suite import load_suite
from contextproof.tokenization import load_tokenizer

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_invalid_margin_and_utilization_values_rejected() -> None:
    with pytest.raises(ValueError, match="token_safety_margin"):
        ModelConfig(token_safety_margin=-0.05)
    with pytest.raises(ValueError, match="token_safety_margin"):
        ModelConfig(token_safety_margin=0.60)
    with pytest.raises(ValueError, match="preflight_warn_utilization"):
        ModelConfig(preflight_warn_utilization=0.0)
    with pytest.raises(ValueError, match="preflight_warn_utilization"):
        ModelConfig(preflight_warn_utilization=1.1)
    with pytest.raises(ValueError, match="max_retries"):
        ModelConfig(max_retries=-1)


def test_safety_margin_disabled_vs_enabled_and_boundary() -> None:
    tok = load_tokenizer("tiktoken:cl100k_base")
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = {c.case_id: c for c in load_suite(REPO_ROOT / "examples" / "suite.jsonl")}
    case = cases["SF-001"]

    no_margin = build_context(
        case,
        corpus,
        1500,
        0.50,
        FillerProfile.NEUTRAL,
        tok,
        output_reserve_tokens=256,
        model_context_limit=2048,
        token_safety_margin=0.0,
    )
    assert no_margin.safety_margin_tokens == 0
    assert no_margin.effective_input_tokens == no_margin.total_input_tokens
    assert no_margin.remaining_capacity_tokens == (
        2048 - 256 - no_margin.total_input_tokens
    )

    with_margin = build_context(
        case,
        corpus,
        1500,
        0.50,
        FillerProfile.NEUTRAL,
        tok,
        output_reserve_tokens=256,
        model_context_limit=2048,
        token_safety_margin=0.10,
    )
    assert with_margin.total_input_tokens == no_margin.total_input_tokens
    assert with_margin.safety_margin_tokens > 0
    assert (
        with_margin.effective_input_tokens
        == with_margin.total_input_tokens + with_margin.safety_margin_tokens
    )

    # Pushing margin over effective budget raises ContextBuildError instead of truncating
    with pytest.raises(ContextBuildError, match="effective_input_tokens"):
        build_context(
            case,
            corpus,
            1650,
            0.50,
            FillerProfile.NEUTRAL,
            tok,
            output_reserve_tokens=256,
            model_context_limit=2048,
            token_safety_margin=0.20,
        )


def test_plan_near_limit_warning_and_cli_output(tmp_path: Path) -> None:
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
    cfg.model.context_limit = 4096
    cfg.model.token_safety_margin = 0.08
    cfg.model.preflight_warn_utilization = 0.85

    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = load_suite(REPO_ROOT / "examples" / "suite.jsonl")
    tok = load_tokenizer("tiktoken:cl100k_base")
    plan = build_run_plan(
        cfg, cases, corpus, tok.tokenizer_identity(), profile_override="pr-smoke", tokenizer=tok
    )
    assert plan.token_safety_margin == 0.08
    assert plan.effective_estimated_input_tokens > plan.estimated_input_tokens
    assert plan.preflight_warnings
    assert "Near context limit" in plan.preflight_warnings[0]

    # Verify CLI plan output shows raw, margin, effective, context limit, remaining capacity
    cfg_file = tmp_path / "cp.yaml"
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.json").write_text(
        '[{"source_id":"s1","content":"45","evidence_blocks":{"e1":"45"}}]',
        encoding="utf-8",
    )
    (tmp_path / "suite.jsonl").write_text(
        '{"case_id":"SF-1","task_family":"single_fact","question":"q","answerable":true,'
        '"answer_contract":{"type":"integer","value":45},"required_evidence_ids":["e1"],"source_ids":["s1"]}\n',
        encoding="utf-8",
    )
    cfg_file.write_text(
        "project:\n  name: p\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: http://x\n  model: m\n  context_limit: 4096\n"
        "  token_safety_margin: 0.08\n  preflight_warn_utilization: 0.85\n",
        encoding="utf-8",
    )
    runner = CliRunner()
    res = runner.invoke(app, ["plan", "--config", str(cfg_file)])
    assert res.exit_code == 0
    assert "Raw estimated input tokens:" in res.stdout
    assert "Applied safety margin: 8.0%" in res.stdout
    assert "Effective estimated input tokens:" in res.stdout
    assert "Configured context limit: 4096" in res.stdout
    assert "Remaining estimated capacity (min):" in res.stdout
    assert "[WARN] Near context limit" in res.stdout


def test_tokenizer_loader_and_count_cache() -> None:
    first = load_tokenizer("tiktoken:cl100k_base")
    second = load_tokenizer("tiktoken:cl100k_base")
    assert first is second
    sample = "Evidence verification text for caching."
    assert first.count_tokens(sample) == len(first.encode(sample))
    assert first.count_tokens(sample) == len(first.encode(sample))
