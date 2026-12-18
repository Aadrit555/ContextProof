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
    # 1. Execution errors or empty plans prevent valid evaluation -> ERROR
    if metrics.total_planned == 0 or (metrics.total_completed == 0 and metrics.total_planned > 0):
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

    has_quality_floors = any(
        (
            policy.min_answer_accuracy is not None,
            policy.min_format_validity is not None,
            policy.min_abstention_rate is not None,
            bool(policy.per_family_min_accuracy),
        )
    )

    # 2. Coverage, missing/incompatible baseline, or missing gated families -> INCONCLUSIVE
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

    for family in policy.per_family_min_accuracy:
        fam_stats = metrics.by_task_family.get(family)
        if not fam_stats or fam_stats.get("accuracy") is None or int(fam_stats.get("completed", 0)) == 0:
            inconclusive_codes.append(f"MISSING_GATED_FAMILY:{family}")
            inconclusive_reasons.append(
                f"Required gated task family '{family}' has no completed variants in this run."
            )

    if policy.min_answer_accuracy is not None and metrics.answer_accuracy.value is None:
        inconclusive_codes.append("UNSCORABLE_METRIC:answer_accuracy")
        inconclusive_reasons.append("Answer accuracy is unscorable (zero answerable variants completed).")

    if policy.min_format_validity is not None and metrics.format_validity.value is None:
        inconclusive_codes.append("UNSCORABLE_METRIC:format_validity")
        inconclusive_reasons.append("Format validity is unscorable (zero variants graded).")

    if policy.min_abstention_rate is not None and metrics.correct_abstention_rate.value is None:
        inconclusive_codes.append("UNSCORABLE_METRIC:correct_abstention_rate")
        inconclusive_reasons.append("Abstention rate is unscorable (zero unanswerable variants completed).")

    if comparison is not None and comparison.compatible:
        for family in policy.per_family_max_accuracy_drop:
            fam_delta = comparison.per_family_deltas.get(family)
            if fam_delta is None or fam_delta.accuracy_delta is None or fam_delta.paired_count == 0:
                inconclusive_codes.append(f"MISSING_PAIRED_FAMILY:{family}")
                inconclusive_reasons.append(
                    f"Required paired task family '{family}' has no matched variants between baseline and candidate."
                )

    if policy.require_baseline_or_floor and comparison is None and not has_quality_floors:
        inconclusive_codes.append("UNBOUNDED_STANDALONE_RUN")
        inconclusive_reasons.append(
            "No baseline comparison or quality floor gates were configured to evaluate release readiness."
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
    if (
        policy.min_answer_accuracy is not None
        and acc is not None
        and acc < policy.min_answer_accuracy
    ):
        block_codes.append("MIN_ACCURACY_VIOLATED")
        block_reasons.append(
            f"Answer accuracy {acc:.4f} < floor {policy.min_answer_accuracy:.4f}."
        )

    fmt_val = metrics.format_validity.value
    if (
        policy.min_format_validity is not None
        and fmt_val is not None
        and fmt_val < policy.min_format_validity
    ):
        block_codes.append("MIN_FORMAT_VALIDITY_VIOLATED")
        block_reasons.append(
            f"Format validity {fmt_val:.4f} < floor {policy.min_format_validity:.4f}."
        )

    abst_val = metrics.correct_abstention_rate.value
    if (
        policy.min_abstention_rate is not None
        and abst_val is not None
        and abst_val < policy.min_abstention_rate
    ):
        block_codes.append("MIN_ABSTENTION_RATE_VIOLATED")
        block_reasons.append(
            f"Abstention rate {abst_val:.4f} < floor {policy.min_abstention_rate:.4f}."
        )

    if policy.max_unsupported_answer_rate is not None:
        unsup = metrics.unsupported_answer_rate.value
        if unsup is not None and unsup > policy.max_unsupported_answer_rate:
            block_codes.append("UNSUPPORTED_ANSWER_RATE_VIOLATED")
            block_reasons.append(
                f"Unsupported answer rate {unsup:.4f} > max {policy.max_unsupported_answer_rate:.4f}."
            )

    for family, floor in policy.per_family_min_accuracy.items():
        fam_stats = metrics.by_task_family[family]
        fam_acc = float(fam_stats["accuracy"])
        if fam_acc < floor:
            block_codes.append(f"FAMILY_FLOOR_VIOLATED:{family}")
            block_reasons.append(
                f"Family '{family}' accuracy {fam_acc:.4f} < {floor:.4f}."
            )

    if comparison is not None and comparison.compatible:
        if comparison.accuracy_delta is not None:
            drop = -comparison.accuracy_delta
            if drop > policy.max_accuracy_drop:
                block_codes.append("ACCURACY_REGRESSION")
                block_reasons.append(
                    f"Accuracy dropped by {drop:.4f} (> max_accuracy_drop {policy.max_accuracy_drop:.4f})."
                )
        for family, fam_delta in comparison.per_family_deltas.items():
            cap = policy.per_family_max_accuracy_drop.get(family, policy.max_family_accuracy_drop)
            if cap is not None and fam_delta.accuracy_delta is not None:
                fam_drop = -fam_delta.accuracy_delta
                if fam_drop > cap:
                    block_codes.append(f"FAMILY_REGRESSION:{family}")
                    block_reasons.append(
                        f"Family '{family}' accuracy dropped by {fam_drop:.4f} (> max {cap:.4f})."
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

    if metrics.coverage_ratio < 1.0 or metrics.total_errors > 0:
        return Verdict(
            status=VerdictStatus.PASS,
            exit_code=VerdictStatus.PASS.exit_code,
            policy_version=policy.policy_version,
            grader_version=GRADER_VERSION,
            reason_codes=["PARTIAL_COVERAGE_PASSED"],
            reasons=[
                f"Partial coverage ({metrics.coverage_ratio:.2%}, "
                f"{metrics.total_errors} error(s)) met non-strict gates."
            ],
            advisory_mode=policy.advisory_mode,
        )

    if comparison is None and not has_quality_floors:
        return Verdict(
            status=VerdictStatus.PASS,
            exit_code=VerdictStatus.PASS.exit_code,
            policy_version=policy.policy_version,
            grader_version=GRADER_VERSION,
            reason_codes=["COVERAGE_ONLY_PASSED"],
            reasons=["Coverage complete; no baseline or accuracy/family floors were configured."],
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
