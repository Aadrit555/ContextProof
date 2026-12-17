"""Deterministic release-gate policy evaluation."""

from __future__ import annotations

from contextproof import GRADER_VERSION
from contextproof.config import GateConfig
from contextproof.models import (
    AggregatedMetrics,
    ComparisonSummary,
    Verdict,
    VerdictStatus,
)


def evaluate_policy(
    metrics: AggregatedMetrics,
    comparison: ComparisonSummary | None,
    policy: GateConfig,
    *,
    baseline_expected: bool = False,
) -> Verdict:
    """Evaluate metrics and comparison against GateConfig to produce PASS/BLOCK/INCONCLUSIVE/ERROR."""
    # 1. Execution errors prevent valid evaluation
    if metrics.total_completed == 0 and metrics.total_planned > 0:
        return Verdict(
            status=VerdictStatus.ERROR,
            exit_code=VerdictStatus.ERROR.exit_code,
            policy_version=policy.policy_version,
            grader_version=GRADER_VERSION,
            reason_codes=["NO_COMPLETED_VARIANTS"],
            reasons=["Zero variants completed successfully."],
            advisory_mode=policy.advisory_mode,
        )

    if metrics.total_errors > 0 and policy.require_complete_coverage:
        return Verdict(
            status=VerdictStatus.ERROR,
            exit_code=VerdictStatus.ERROR.exit_code,
            policy_version=policy.policy_version,
            grader_version=GRADER_VERSION,
            reason_codes=["EXECUTION_ERRORS_PRESENT"],
            reasons=[
                f"{metrics.total_errors} planned variant(s) failed with execution errors."
            ],
            advisory_mode=policy.advisory_mode,
        )

    # 2. Coverage or baseline incompatibility -> INCONCLUSIVE
    inconclusive_codes: list[str] = []
    inconclusive_reasons: list[str] = []
    if policy.require_complete_coverage and metrics.coverage_ratio < 1.0:
        inconclusive_codes.append("INCOMPLETE_COVERAGE")
        inconclusive_reasons.append(
            f"Coverage {metrics.coverage_ratio:.2%} < 100% required."
        )

    if baseline_expected and comparison is None:
        inconclusive_codes.append("MISSING_BASELINE")
        inconclusive_reasons.append("Baseline comparison was expected but not available.")

    if comparison is not None and not comparison.compatible:
        inconclusive_codes.append("INCOMPATIBLE_BASELINE")
        inconclusive_reasons.extend(comparison.incompatibility_reasons)

    if policy.require_evidence_ids and metrics.unavailable_evidence_count > 0:
        inconclusive_codes.append("EVIDENCE_UNAVAILABLE")
        inconclusive_reasons.append(
            f"{metrics.unavailable_evidence_count} answerable variant(s) omitted required evidence IDs."
        )

    if inconclusive_codes:
        return Verdict(
            status=VerdictStatus.INCONCLUSIVE,
            exit_code=VerdictStatus.INCONCLUSIVE.exit_code,
            policy_version=policy.policy_version,
            grader_version=GRADER_VERSION,
            reason_codes=inconclusive_codes,
            reasons=inconclusive_reasons,
            advisory_mode=policy.advisory_mode,
        )

    # 3. Quality floors and regression thresholds -> BLOCK
    block_codes: list[str] = []
    block_reasons: list[str] = []

    acc = metrics.answer_accuracy.value
    if policy.min_answer_accuracy is not None and acc is not None:
        if acc < policy.min_answer_accuracy:
            block_codes.append("MIN_ACCURACY_VIOLATED")
            block_reasons.append(
                f"Answer accuracy {acc:.4f} < floor {policy.min_answer_accuracy:.4f}."
            )

    if policy.max_unsupported_answer_rate is not None:
        unsup = metrics.unsupported_answer_rate.value
        if unsup is not None and unsup > policy.max_unsupported_answer_rate:
            block_codes.append("UNSUPPORTED_ANSWER_RATE_VIOLATED")
            block_reasons.append(
                f"Unsupported answer rate {unsup:.4f} > max {policy.max_unsupported_answer_rate:.4f}."
            )

    for family, floor in policy.per_family_min_accuracy.items():
        fam_stats = metrics.by_task_family.get(family)
        if fam_stats and fam_stats.get("accuracy") is not None:
            if float(fam_stats["accuracy"]) < floor:
                block_codes.append(f"FAMILY_FLOOR_VIOLATED:{family}")
                block_reasons.append(
                    f"Family '{family}' accuracy {fam_stats['accuracy']:.4f} < {floor:.4f}."
                )

    if comparison is not None and comparison.compatible:
        if comparison.accuracy_delta is not None:
            drop = -comparison.accuracy_delta
            if drop > policy.max_accuracy_drop:
                block_codes.append("ACCURACY_REGRESSION")
                block_reasons.append(
                    f"Accuracy dropped by {drop:.4f} (> max_accuracy_drop {policy.max_accuracy_drop:.4f})."
                )
        if comparison.evidence_recall_delta is not None:
            ev_drop = -comparison.evidence_recall_delta
            if ev_drop > policy.max_evidence_recall_drop:
                block_codes.append("EVIDENCE_RECALL_REGRESSION")
                block_reasons.append(
                    f"Evidence recall dropped by {ev_drop:.4f} (> max {policy.max_evidence_recall_drop:.4f})."
                )
        if policy.fail_on_critical_case_regression and comparison.critical_regressions:
            block_codes.append("CRITICAL_CASE_REGRESSION")
            block_reasons.append(
                "Critical case(s) regressed: " + ", ".join(comparison.critical_regressions)
            )

    if policy.require_tool_policy and metrics.tool_policy_pass_rate is not None:
        t_val = metrics.tool_policy_pass_rate.value
        if t_val is not None and t_val < 1.0:
            block_codes.append("TOOL_POLICY_VIOLATION")
            block_reasons.append(
                f"Agent tool policy pass rate {t_val:.4f} < 1.0000."
            )

    if block_codes:
        return Verdict(
            status=VerdictStatus.BLOCK,
            exit_code=VerdictStatus.BLOCK.exit_code,
            policy_version=policy.policy_version,
            grader_version=GRADER_VERSION,
            reason_codes=block_codes,
            reasons=block_reasons,
            advisory_mode=policy.advisory_mode,
        )

    return Verdict(
        status=VerdictStatus.PASS,
        exit_code=VerdictStatus.PASS.exit_code,
        policy_version=policy.policy_version,
        grader_version=GRADER_VERSION,
        reason_codes=["ALL_CHECKS_PASSED"],
        reasons=["Coverage complete and all configured quality gates passed."],
        advisory_mode=policy.advisory_mode,
    )
