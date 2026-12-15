"""Unit tests for token-aware context builder, placement, and filler."""

from __future__ import annotations

from pathlib import Path

import pytest

from contextproof.context.builder import build_context
from contextproof.corpus import load_source_manifest
from contextproof.errors import ContextBuildError
from contextproof.models import FillerProfile
from contextproof.suite import load_suite
from contextproof.tokenization import load_tokenizer

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_context_placement_positions_and_filler_profiles() -> None:
    tok = load_tokenizer("tiktoken:cl100k_base")
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = {c.case_id: c for c in load_suite(REPO_ROOT / "examples" / "suite.jsonl")}
    case = cases["SF-001"]

    beg = build_context(case, corpus, 1200, 0.10, FillerProfile.NEUTRAL, tok, model_context_limit=4096)
    mid = build_context(case, corpus, 1200, 0.50, FillerProfile.NEUTRAL, tok, model_context_limit=4096)
    end = build_context(case, corpus, 1200, 0.90, FillerProfile.NEUTRAL, tok, model_context_limit=4096)

    pos_beg = beg.evidence_spans[0].actual_relative_position
    pos_mid = mid.evidence_spans[0].actual_relative_position
    pos_end = end.evidence_spans[0].actual_relative_position
    assert pos_beg < pos_mid < pos_end
    assert "[FILLER:NEUTRAL]" in mid.rendered_context

    comp = build_context(case, corpus, 1200, 0.50, FillerProfile.COMPETITIVE, tok, model_context_limit=4096)
    assert "[FILLER:COMPETITIVE]" in comp.rendered_context
    assert beg.actual_context_tokens <= 1250


def test_no_evidence_control_omits_sources() -> None:
    tok = load_tokenizer("tiktoken:cl100k_base")
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = {c.case_id: c for c in load_suite(REPO_ROOT / "examples" / "suite.jsonl")}
    ctrl = build_context(
        cases["MH-003"],
        corpus,
        600,
        0.50,
        FillerProfile.NEUTRAL,
        tok,
        model_context_limit=4096,
        is_no_evidence_control=True,
    )
    assert ctrl.evidence_spans == []
    assert "Elena Rostova" not in ctrl.rendered_context


def test_context_budget_preflight_failure() -> None:
    tok = load_tokenizer("tiktoken:cl100k_base")
    corpus = load_source_manifest(REPO_ROOT / "examples" / "corpus")
    cases = {c.case_id: c for c in load_suite(REPO_ROOT / "examples" / "suite.jsonl")}
    with pytest.raises(ContextBuildError):
        build_context(
            cases["SF-001"],
            corpus,
            1000,
            0.50,
            FillerProfile.NEUTRAL,
            tok,
            output_reserve_tokens=200,
            model_context_limit=220,
        )
