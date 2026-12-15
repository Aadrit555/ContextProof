"""Deterministic abstention, unsupported-answer, and false-refusal grader."""

from __future__ import annotations

from contextproof.models import AbstentionGrade, AnswerContract


def is_abstention(raw_answer: str | None, contract: AnswerContract) -> bool:
    """Return True if raw_answer expresses abstention using declared phrases."""
    if raw_answer is None or not raw_answer.strip():
        return False
    lowered = " ".join(raw_answer.split()).casefold()
    return any(phrase.casefold() in lowered for phrase in contract.abstention_phrases)


def grade_abstention(
    raw_answer: str | None,
    answerable: bool,
    contract: AnswerContract,
) -> AbstentionGrade:
    """Distinguish correct abstention, unsupported answer, and false refusal."""
    abstained = is_abstention(raw_answer, contract)
    if not answerable:
        if abstained:
            return AbstentionGrade(
                applicable=True,
                correct_abstention=True,
                reason="correct_abstention",
            )
        return AbstentionGrade(
            applicable=True,
            unsupported_answer=True,
            reason="unsupported_answer_on_unanswerable_case",
        )

    if abstained:
        return AbstentionGrade(
            applicable=True,
            false_refusal=True,
            reason="false_refusal_on_answerable_case",
        )
    return AbstentionGrade(applicable=False, reason="answered_answerable_case")
