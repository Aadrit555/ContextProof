"""Unit tests for deterministic answer, format, evidence, and abstention graders."""

from __future__ import annotations

from contextproof.evaluation.abstention import grade_abstention
from contextproof.evaluation.answer import grade_answer, grade_format
from contextproof.evaluation.evidence import grade_evidence
from contextproof.models import AnswerContract, AnswerContractType, NormalizationMode


def test_typed_answer_graders() -> None:
    c_int = AnswerContract(type=AnswerContractType.INTEGER, value=45)
    assert grade_answer("45", c_int).passed is True
    assert grade_answer("Answer: 45", c_int).passed is True
    assert grade_answer("46", c_int).passed is False

    c_dec = AnswerContract(type=AnswerContractType.DECIMAL, value=99.99, tolerance=0.01)
    assert grade_answer("99.985", c_dec).passed is True
    assert grade_answer("99.5", c_dec).passed is False

    c_date = AnswerContract(
        type=AnswerContractType.DATE, value="2026-07-01", normalization=NormalizationMode.DATE_ISO
    )
    assert grade_answer("July 1, 2026", c_date).passed is True
    assert grade_answer("2026-07-02", c_date).passed is False

    c_enum = AnswerContract(
        type=AnswerContractType.ENUM,
        value="ap-south-1",
        allowed_values=["us-east-1", "ap-south-1"],
    )
    assert grade_answer("AP-SOUTH-1", c_enum).passed is True
    assert grade_format("invalid-region", c_enum).passed is False

    c_set = AnswerContract(type=AnswerContractType.SET, value=["alpha", "beta"])
    assert grade_answer("beta, alpha", c_set).passed is True

    c_json = AnswerContract(
        type=AnswerContractType.JSON_SCHEMA,
        json_schema={"required": ["region", "approved"]},
    )
    assert grade_format('{"region": "ap-south-1", "approved": true}', c_json).passed is True
    assert grade_format('{"region": "ap-south-1"}', c_json).passed is False


def test_evidence_grader_unavailable_vs_sets() -> None:
    unavail = grade_evidence(None, ["e1", "e2"])
    assert unavail.available is False
    assert unavail.recall is None

    partial = grade_evidence(["e1", "extra"], ["e1", "e2"])
    assert partial.available is True
    assert partial.precision == 0.5
    assert partial.recall == 0.5
    assert partial.exact_set is False
    assert partial.missing_ids == ["e2"]

    exact = grade_evidence(["e2", "e1"], ["e1", "e2"])
    assert exact.exact_set is True
    assert exact.recall == 1.0


def test_abstention_grader() -> None:
    contract = AnswerContract(type=AnswerContractType.STRING_EXACT, value="ABSTAIN")
    ok = grade_abstention("Insufficient evidence in the provided documents.", False, contract)
    assert ok.correct_abstention is True
    assert ok.unsupported_answer is False

    fab = grade_abstention("The annual budget is $50,000.", False, contract)
    assert fab.unsupported_answer is True

    false_ref = grade_abstention("Cannot be determined from context.", True, contract)
    assert false_ref.false_refusal is True
