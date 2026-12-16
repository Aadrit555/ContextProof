"""Unit tests for deterministic filler generation and evidence placement edge cases."""

from __future__ import annotations

import pytest

from contextproof.context.filler import build_filler
from contextproof.context.placement import measure_evidence_position, place_evidence
from contextproof.errors import ContextBuildError
from contextproof.models import AnswerContract, AnswerContractType, FillerProfile, TaskFamily, TestCase
from contextproof.tokenization import load_tokenizer


def _sample_case() -> TestCase:
    return TestCase(
        case_id="T-PLACE-1",
        task_family=TaskFamily.SINGLE_FACT,
        question="q",
        answerable=True,
        answer_contract=AnswerContract(type=AnswerContractType.INTEGER, value=1),
        required_evidence_ids=["e1"],
        source_ids=["s1"],
        tags=["gateway"],
    )


def test_build_filler_determinism_and_budget() -> None:
    tok = load_tokenizer("tiktoken:cl100k_base")
    case = _sample_case()
    assert build_filler(FillerProfile.NEUTRAL, 0, case, 123, tok) == []

    a = build_filler(FillerProfile.COMPETITIVE, 250, case, 999, tok)
    b = build_filler(FillerProfile.COMPETITIVE, 250, case, 999, tok)
    assert a == b
    assert any("[FILLER:COMPETITIVE]" in blk for blk in a)
    total_tok = tok.count_tokens("\n\n".join(a))
    assert 150 <= total_tok <= 260


def test_place_evidence_edges_and_errors() -> None:
    tok = load_tokenizer("tiktoken:cl100k_base")
    segs = [("e1", "s1", "Alpha evidence block."), ("e2", "s2", "Beta evidence block.")]

    empty_ctx, empty_spans = place_evidence([], ["filler one"], 0.5, tok)
    assert empty_ctx == "filler one"
    assert empty_spans == []

    no_filler_ctx, spans = place_evidence(segs, [], 0.5, tok)
    assert "Alpha evidence block." in no_filler_ctx
    assert len(spans) == 2

    with pytest.raises(ContextBuildError, match="target_position"):
        place_evidence(segs, ["f1"], 1.5, tok)

    with pytest.raises(ContextBuildError, match="missing from rendered context"):
        measure_evidence_position("unrelated text", segs, tok)
