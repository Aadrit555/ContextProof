"""Verdict formatting helpers."""

from __future__ import annotations

from contextproof.models import Verdict, VerdictStatus


def format_verdict_summary(verdict: Verdict) -> str:
    """Return a concise single-paragraph verdict summary."""
    reasons = "; ".join(verdict.reasons) if verdict.reasons else "none"
    advisory = " [ADVISORY]" if verdict.advisory_mode else ""
    return f"Verdict: {verdict.status.value}{advisory} (exit={verdict.exit_code}) — {reasons}"


def format_verdict_next_steps(
    verdict: Verdict,
    *,
    config_flag: str = "contextproof.yaml",
    run_dir: str | None = None,
) -> list[str]:
    """Return concrete, ordered beginner-friendly next CLI actions for a Verdict."""
    codes = set(verdict.reason_codes)
    hints: list[str] = []

    if "NO_COMPLETED_VARIANTS" in codes or "EXECUTION_ERRORS_PRESENT" in codes:
        hints.append("Check local/remote endpoints: contextproof targets discover")
        hints.append(
            f"Verify config & connectivity: contextproof doctor -c {config_flag} --check-endpoint"
        )
        hints.append(
            f"Retry failed variants without rerunning completed ones: "
            f"contextproof run --resume-failed -c {config_flag}"
        )
        return hints

    if "MISSING_BASELINE" in codes:
        hints.append(
            f"Pin current run as baseline: contextproof baseline save --name main -c {config_flag}"
        )
    if "INCOMPATIBLE_BASELINE" in codes:
        hints.append(
            "Check expected_changes in comparison config or save a fresh baseline for this model/tokenizer."
        )
    if "INCOMPLETE_COVERAGE" in codes:
        hints.append(f"Resume missing variants: contextproof run --resume-failed -c {config_flag}")
    if any(c.startswith("MISSING_GATED_FAMILY:") for c in codes):
        hints.append(
            "Run a profile/max_cases that includes all gated task families, or update per_family_min_accuracy."
        )
    if "UNBOUNDED_STANDALONE_RUN" in codes or "COVERAGE_ONLY_PASSED" in codes:
        hints.append(
            f"Pin a baseline or add gate floors (min_answer_accuracy / per_family_min_accuracy): "
            f"contextproof baseline save --name main -c {config_flag}"
        )
    if verdict.status == VerdictStatus.BLOCK:
        if run_dir:
            hints.append(f"Inspect failing variants & explanations in: {run_dir}/report.html")
        hints.append(
            "Review failing task families or adjust gate thresholds in your config before CI promotion."
        )
    elif verdict.status == VerdictStatus.PASS and not hints:
        hints.append(f"Pin/update baseline if ready: contextproof baseline save --name main -c {config_flag}")

    return hints
