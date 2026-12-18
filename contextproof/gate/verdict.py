"""Verdict formatting helpers."""

from __future__ import annotations

from contextproof.models import Verdict


def format_verdict_summary(verdict: Verdict) -> str:
    """Return a concise single-paragraph verdict summary."""
    reasons = "; ".join(verdict.reasons) if verdict.reasons else "none"
    advisory = " [ADVISORY]" if verdict.advisory_mode else ""
    return f"Verdict: {verdict.status.value}{advisory} (exit={verdict.exit_code}) — {reasons}"
