"""Deterministic rule-based answer and format graders."""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from jsonschema import ValidationError as JsonSchemaValidationError
from jsonschema import validate as jsonschema_validate

from contextproof.evaluation.normalize import normalize_answer, normalize_text, parse_iso_date
from contextproof.models import (
    AnswerContract,
    AnswerContractType,
    AnswerGrade,
    FormatGrade,
    NormalizationMode,
)

_NUMBER_RE = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")


def _extract_candidate_text(raw_answer: str) -> str:
    """Extract primary answer line if model prefixed with 'Answer:' or similar."""
    lines = [ln.strip() for ln in raw_answer.strip().splitlines() if ln.strip()]
    if not lines:
        return ""
    first = lines[0]
    for prefix in ("answer:", "final answer:"):
        if first.casefold().startswith(prefix):
            return first[len(prefix) :].strip()
    return raw_answer.strip()


def _parse_number(raw: Any, *, strict: bool = False) -> Decimal | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return Decimal(str(raw))
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    matches = _NUMBER_RE.findall(cleaned)
    if not matches:
        return None
    parsed_vals: list[Decimal] = []
    for tok in matches:
        try:
            parsed_vals.append(Decimal(tok.replace(",", "")))
        except InvalidOperation:
            continue
    if not parsed_vals:
        return None
    if strict and len(set(parsed_vals)) > 1:
        return None
    return parsed_vals[0]


def _parse_list_items(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    text = str(raw).strip()
    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    parts = re.split(r"[,;\n]+", text)
    return [p.strip() for p in parts if p.strip()]


def grade_format(raw_answer: str | None, contract: AnswerContract) -> FormatGrade:
    """Check whether raw_answer satisfies the structural output contract."""
    if raw_answer is None or not raw_answer.strip():
        return FormatGrade(passed=False, reason="empty_response")

    ctype = contract.type
    if ctype == AnswerContractType.INTEGER:
        num = _parse_number(raw_answer)
        if num is None or num != num.to_integral_value():
            return FormatGrade(passed=False, reason="expected_integer")
        return FormatGrade(passed=True, reason="valid_integer")

    if ctype == AnswerContractType.DECIMAL:
        if _parse_number(raw_answer) is None:
            return FormatGrade(passed=False, reason="expected_decimal")
        return FormatGrade(passed=True, reason="valid_decimal")

    if ctype == AnswerContractType.DATE:
        if parse_iso_date(_extract_candidate_text(raw_answer)) is None:
            return FormatGrade(passed=False, reason="expected_date")
        return FormatGrade(passed=True, reason="valid_date")

    if ctype == AnswerContractType.ENUM:
        allowed = contract.allowed_values or (
            [str(contract.value), *contract.aliases] if contract.value is not None else []
        )
        norm_actual = normalize_text(_extract_candidate_text(raw_answer), contract.normalization)
        norm_allowed = {normalize_text(a, contract.normalization) for a in allowed}
        if allowed and norm_actual not in norm_allowed:
            return FormatGrade(passed=False, reason="value_not_in_enum")
        return FormatGrade(passed=True, reason="valid_enum")

    if ctype == AnswerContractType.JSON_SCHEMA:
        try:
            parsed = json.loads(raw_answer)
        except json.JSONDecodeError:
            return FormatGrade(passed=False, reason="invalid_json")
        if not isinstance(parsed, dict):
            return FormatGrade(passed=False, reason="expected_json_object")
        if contract.json_schema:
            try:
                jsonschema_validate(instance=parsed, schema=contract.json_schema)
            except JsonSchemaValidationError as exc:
                return FormatGrade(passed=False, reason=f"json_schema_invalid:{exc.message}")
        return FormatGrade(passed=True, reason="valid_json_schema")

    return FormatGrade(passed=True, reason="valid_text")


def grade_answer(
    raw_answer: str | None,
    contract: AnswerContract,
    *,
    strict_numeric: bool = False,
) -> AnswerGrade:
    """Deterministically grade actual answer against AnswerContract."""
    if raw_answer is None or not raw_answer.strip():
        return AnswerGrade(
            passed=False,
            score=0.0,
            reason="empty_response",
            normalized_actual=None,
            normalized_expected=contract.value,
        )

    candidate = _extract_candidate_text(raw_answer)
    ctype = contract.type

    if ctype in (AnswerContractType.STRING_EXACT, AnswerContractType.ENUM):
        norm_actual = normalize_answer(candidate, contract)
        expected_variants = [contract.value, *contract.aliases]
        norm_expected_list = [
            normalize_answer(v, contract) for v in expected_variants if v is not None
        ]
        # Exact match or clean containment of exact token when answer includes brief framing
        passed = norm_actual in norm_expected_list
        return AnswerGrade(
            passed=passed,
            score=1.0 if passed else 0.0,
            reason="exact_match" if passed else "mismatch",
            normalized_actual=norm_actual,
            normalized_expected=norm_expected_list[0] if norm_expected_list else None,
        )

    if ctype == AnswerContractType.INTEGER:
        actual_num = _parse_number(candidate, strict=strict_numeric)
        expected_num = _parse_number(contract.value)
        if actual_num is None or expected_num is None:
            return AnswerGrade(
                passed=False,
                score=0.0,
                reason="unparseable_integer",
                normalized_actual=candidate,
                normalized_expected=contract.value,
            )
        passed = actual_num == expected_num
        return AnswerGrade(
            passed=passed,
            score=1.0 if passed else 0.0,
            reason="integer_match" if passed else "integer_mismatch",
            normalized_actual=int(actual_num) if actual_num == actual_num.to_integral_value() else float(actual_num),
            normalized_expected=int(expected_num),
        )

    if ctype == AnswerContractType.DECIMAL:
        actual_num = _parse_number(candidate, strict=strict_numeric)
        expected_num = _parse_number(contract.value)
        if actual_num is None or expected_num is None:
            return AnswerGrade(
                passed=False,
                score=0.0,
                reason="unparseable_decimal",
                normalized_actual=candidate,
                normalized_expected=contract.value,
            )
        tol = Decimal(str(contract.tolerance))
        passed = abs(actual_num - expected_num) <= tol
        return AnswerGrade(
            passed=passed,
            score=1.0 if passed else 0.0,
            reason="decimal_within_tolerance" if passed else "decimal_mismatch",
            normalized_actual=float(actual_num),
            normalized_expected=float(expected_num),
        )

    if ctype == AnswerContractType.DATE:
        actual_date = parse_iso_date(candidate)
        expected_date = parse_iso_date(str(contract.value))
        passed = actual_date is not None and actual_date == expected_date
        return AnswerGrade(
            passed=passed,
            score=1.0 if passed else 0.0,
            reason="date_match" if passed else "date_mismatch",
            normalized_actual=actual_date,
            normalized_expected=expected_date,
        )

    if ctype in (AnswerContractType.SET, AnswerContractType.LIST):
        actual_items = [
            normalize_text(x, contract.normalization) for x in _parse_list_items(candidate)
        ]
        expected_items = [
            normalize_text(str(x), contract.normalization) for x in (contract.value or [])
        ]
        if contract.ordered or ctype == AnswerContractType.LIST and contract.ordered:
            passed = actual_items == expected_items
        else:
            passed = set(actual_items) == set(expected_items)
        return AnswerGrade(
            passed=passed,
            score=1.0 if passed else 0.0,
            reason="collection_match" if passed else "collection_mismatch",
            normalized_actual=actual_items,
            normalized_expected=expected_items,
        )

    if ctype == AnswerContractType.JSON_SCHEMA:
        fmt = grade_format(raw_answer, contract)
        if not fmt.passed:
            return AnswerGrade(
                passed=False,
                score=0.0,
                reason=fmt.reason,
                normalized_actual=raw_answer,
                normalized_expected=contract.value,
            )
        parsed = json.loads(raw_answer)
        if contract.value is not None:
            passed = parsed == contract.value
            return AnswerGrade(
                passed=passed,
                score=1.0 if passed else 0.0,
                reason="json_match" if passed else "json_mismatch",
                normalized_actual=parsed,
                normalized_expected=contract.value,
            )
        return AnswerGrade(
            passed=True,
            score=1.0,
            reason="json_schema_valid",
            normalized_actual=parsed,
            normalized_expected=None,
        )

    norm_a = normalize_text(candidate, NormalizationMode.CASEFOLD_TRIM)
    norm_e = normalize_text(str(contract.value or ""), NormalizationMode.CASEFOLD_TRIM)
    passed = norm_a == norm_e
    return AnswerGrade(
        passed=passed,
        score=1.0 if passed else 0.0,
        reason="fallback_match" if passed else "fallback_mismatch",
        normalized_actual=norm_a,
        normalized_expected=norm_e,
    )
