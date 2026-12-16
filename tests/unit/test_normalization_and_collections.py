"""Unit tests for conservative normalization, date parsing, and collection contracts."""

from __future__ import annotations

from contextproof.evaluation.answer import grade_answer, grade_format
from contextproof.evaluation.normalize import normalize_text, parse_iso_date
from contextproof.models import AnswerContract, AnswerContractType, NormalizationMode


def test_normalization_modes() -> None:
    assert normalize_text("  Hello,   World! ", NormalizationMode.NONE) == "  Hello,   World! "
    assert normalize_text("  Hello,   World! ", NormalizationMode.TRIM) == "Hello, World!"
    assert normalize_text("  AP-South-1 ", NormalizationMode.CASEFOLD_TRIM) == "ap-south-1"
    assert normalize_text("TLS 1.3!", NormalizationMode.ALNUM_CASEFOLD) == "tls 1 3"
    assert normalize_text("August 1, 2026", NormalizationMode.DATE_ISO) == "2026-08-01"


def test_parse_iso_date_formats() -> None:
    assert parse_iso_date("2026-07-01") == "2026-07-01"
    assert parse_iso_date("2026/07/01") == "2026-07-01"
    assert parse_iso_date("01-07-2026") == "2026-07-01"
    assert parse_iso_date("July 1, 2026") == "2026-07-01"
    assert parse_iso_date("1 Jul 2026") == "2026-07-01"
    assert parse_iso_date("not-a-date") is None


def test_ordered_list_aliases_and_json_contracts() -> None:
    ordered_list = AnswerContract(
        type=AnswerContractType.LIST,
        value=["first", "second"],
        ordered=True,
    )
    assert grade_answer('["first", "second"]', ordered_list).passed is True
    assert grade_answer('["second", "first"]', ordered_list).passed is False

    aliased = AnswerContract(
        type=AnswerContractType.STRING_EXACT,
        value="TLS 1.3",
        aliases=["1.3", "TLSv1.3"],
    )
    assert grade_answer("Answer: TLSv1.3", aliased).passed is True

    json_c = AnswerContract(
        type=AnswerContractType.JSON_SCHEMA,
        value={"region": "ap-south-1"},
        json_schema={"required": ["region"]},
    )
    assert grade_format("not json", json_c).reason == "invalid_json"
    assert grade_format("[1, 2]", json_c).reason == "expected_json_object"
    assert grade_answer('{"region": "ap-south-1"}', json_c).passed is True
    assert grade_answer('{"region": "us-east-1"}', json_c).passed is False
