"""Conservative, contract-declared answer normalization."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Any

from contextproof.models import AnswerContract, NormalizationMode


def normalize_text(value: str, mode: NormalizationMode) -> str:
    """Apply Unicode NFC normalization plus the contract-declared normalization mode."""
    text = unicodedata.normalize("NFC", value)
    if mode == NormalizationMode.NONE:
        return text
    if mode == NormalizationMode.TRIM:
        return " ".join(text.split())
    if mode == NormalizationMode.CASEFOLD_TRIM:
        return " ".join(text.split()).casefold()
    if mode == NormalizationMode.ALNUM_CASEFOLD:
        cleaned = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
        return " ".join(cleaned.split()).casefold()
    if mode == NormalizationMode.DATE_ISO:
        return parse_iso_date(text) or " ".join(text.split()).casefold()
    return text


def parse_iso_date(text: str) -> str | None:
    """Parse common date formats into YYYY-MM-DD."""
    cleaned = " ".join(text.strip().split())
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d %B %Y", "%B %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    try:
        return date.fromisoformat(cleaned).isoformat()
    except ValueError:
        return None


def normalize_answer(value: Any, contract: AnswerContract) -> Any:
    """Normalize an answer value according to its AnswerContract."""
    if value is None:
        return None
    if isinstance(value, list):
        return [normalize_text(str(v), contract.normalization) for v in value]
    return normalize_text(str(value), contract.normalization)
