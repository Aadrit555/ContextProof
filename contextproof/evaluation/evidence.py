"""Set-based deterministic evidence ID grader."""

from __future__ import annotations

from contextproof.models import EvidenceGrade


def grade_evidence(
    actual_ids: list[str] | None,
    required_ids: list[str],
) -> EvidenceGrade:
    """Grade returned evidence IDs against required_ids.

    If actual_ids is None (e.g. black-box endpoint), returns available=False
    instead of fabricating zero precision/recall.
    """
    if actual_ids is None:
        return EvidenceGrade(available=False)

    actual_set = {x.strip() for x in actual_ids if x.strip()}
    required_set = {x.strip() for x in required_ids if x.strip()}

    if not required_set and not actual_set:
        return EvidenceGrade(
            available=True,
            precision=1.0,
            recall=1.0,
            exact_set=True,
        )

    overlap = actual_set & required_set
    precision = len(overlap) / len(actual_set) if actual_set else 0.0
    recall = len(overlap) / len(required_set) if required_set else (1.0 if not actual_set else 0.0)
    exact_set = actual_set == required_set
    return EvidenceGrade(
        available=True,
        precision=round(precision, 4),
        recall=round(recall, 4),
        exact_set=exact_set,
        missing_ids=sorted(required_set - actual_set),
        extra_ids=sorted(actual_set - required_set),
    )
