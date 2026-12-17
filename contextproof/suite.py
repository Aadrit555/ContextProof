"""JSONL test-suite loader and contract validator."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from contextproof.errors import ValidationError
from contextproof.models import AnswerContractType, CaseStatus, SourceDocument, TestCase


def load_suite(path: str | Path) -> list[TestCase]:
    """Load and parse a JSONL suite file."""
    suite_path = Path(path)
    if not suite_path.exists():
        raise ValidationError(f"Suite file not found: {suite_path}")

    cases: list[TestCase] = []
    seen_ids: set[str] = set()
    lines = suite_path.read_text(encoding="utf-8").splitlines()
    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"{suite_path}:{line_no}: invalid JSON: {exc}") from exc
        try:
            case = TestCase.model_validate(payload)
        except Exception as exc:
            raise ValidationError(f"{suite_path}:{line_no}: invalid case schema: {exc}") from exc
        if case.case_id in seen_ids:
            raise ValidationError(f"{suite_path}:{line_no}: duplicate case_id '{case.case_id}'")
        seen_ids.add(case.case_id)
        cases.append(case)

    if not cases:
        raise ValidationError(f"Suite {suite_path} contains no test cases")
    return cases


def validate_case(
    case: TestCase,
    corpus: dict[str, SourceDocument],
    *,
    allow_drafts: bool = False,
) -> list[str]:
    """Validate a single case against the corpus; return list of error strings."""
    errors: list[str] = []
    if case.status == CaseStatus.DRAFT and not allow_drafts:
        errors.append(
            f"{case.case_id}: case status is 'draft'; review and set status='approved' before execution"
        )

    is_agent_case = case.agent_spec is not None
    if is_agent_case and case.agent_spec is not None:
        if case.agent_spec.max_turns < 1:
            errors.append(f"{case.case_id}: agent_spec.max_turns must be >= 1")
    elif not case.source_ids:
        errors.append(f"{case.case_id}: source_ids cannot be empty")

    for sid in case.source_ids:
        if sid not in corpus:
            errors.append(f"{case.case_id}: unknown source_id '{sid}'")

    available_evidence: set[str] = set()
    for sid in case.source_ids:
        if sid in corpus:
            available_evidence.update(corpus[sid].evidence_blocks.keys())

    if case.answerable:
        if (
            case.answer_contract.value is None
            and case.answer_contract.type != AnswerContractType.JSON_SCHEMA
        ):
            errors.append(f"{case.case_id}: answerable case missing answer_contract.value")
        if not is_agent_case and not case.required_evidence_ids:
            errors.append(f"{case.case_id}: answerable case missing required_evidence_ids")
    else:
        if case.required_evidence_ids:
            errors.append(f"{case.case_id}: unanswerable case must not require evidence IDs")

    for eid in case.required_evidence_ids:
        if eid not in available_evidence:
            errors.append(
                f"{case.case_id}: required_evidence_id '{eid}' not defined in referenced sources"
            )

    if (
        case.answer_contract.type == AnswerContractType.ENUM
        and not case.answer_contract.allowed_values
        and case.answer_contract.value is None
    ):
        errors.append(f"{case.case_id}: enum contract requires value or allowed_values")

    if case.answer_contract.type == AnswerContractType.JSON_SCHEMA and not case.answer_contract.json_schema:
        errors.append(f"{case.case_id}: json_schema contract requires json_schema definition")

    return errors


def validate_suite(
    cases: list[TestCase],
    corpus: dict[str, SourceDocument],
    *,
    allow_drafts: bool = False,
) -> None:
    """Validate all cases in a suite against corpus; raise ValidationError on any failure."""
    all_errors: list[str] = []
    for case in cases:
        all_errors.extend(validate_case(case, corpus, allow_drafts=allow_drafts))
    if all_errors:
        raise ValidationError("Suite validation failed:\n  - " + "\n  - ".join(all_errors))


def hash_suite(cases: list[TestCase]) -> str:
    """Deterministic SHA-256 hash of suite cases."""
    payload = [c.model_dump() for c in cases]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def hash_gold_contract(case: TestCase) -> str:
    """Hash of a case's question, answerability, contract, and required evidence."""
    payload = {
        "case_id": case.case_id,
        "question": case.question,
        "answerable": case.answerable,
        "answer_contract": case.answer_contract.model_dump(),
        "required_evidence_ids": sorted(case.required_evidence_ids),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]
