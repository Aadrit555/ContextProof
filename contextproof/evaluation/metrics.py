"""Result grading orchestrator and slice-based metrics aggregator."""

from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any

from contextproof.config import PricingConfig
from contextproof.evaluation.abstention import grade_abstention
from contextproof.evaluation.answer import grade_answer, grade_format
from contextproof.evaluation.evidence import grade_evidence
from contextproof.models import (
    AggregatedMetrics,
    AnswerGrade,
    RatioMetric,
    TestCase,
    VariantResult,
)


def grade_results(
    results: list[VariantResult],
    cases_by_id: dict[str, TestCase],
) -> list[VariantResult]:
    """Attach deterministic answer, format, evidence, and abstention grades to each result."""
    for res in results:
        if res.execution_error is not None:
            continue
        # Preserve pre-computed grades when raw_answer was already redacted after execution
        if res.raw_answer == "[REDACTED]" and res.answer_grade is not None:
            continue
        case = cases_by_id[res.case_id]
        res.format_grade = grade_format(res.raw_answer, case.answer_contract)
        res.abstention_grade = grade_abstention(
            res.raw_answer, case.answerable, case.answer_contract
        )
        if case.answerable:
            res.answer_grade = grade_answer(
                res.raw_answer, case.answer_contract, strict_numeric=case.strict_numeric
            )
        else:
            passed = res.abstention_grade.correct_abstention
            res.answer_grade = AnswerGrade(
                passed=passed,
                score=1.0 if passed else 0.0,
                reason=res.abstention_grade.reason,
                normalized_actual=res.raw_answer,
                normalized_expected="ABSTAIN",
            )
        res.evidence_grade = grade_evidence(
            res.returned_evidence_ids,
            case.required_evidence_ids if case.answerable else [],
        )
        res.retrieval_grade = grade_evidence(
            res.retrieved_evidence_ids,
            case.required_evidence_ids if case.answerable else [],
        )
    return results


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return round(values[0], 2)
    sorted_vals = sorted(values)
    k = (len(sorted_vals) - 1) * pct
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return round(sorted_vals[f], 2)
    return round(sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f), 2)


def _slice_stats(items: list[VariantResult]) -> dict[str, Any]:
    graded = [r for r in items if r.execution_error is None and r.answer_grade is not None]
    passed = sum(1 for r in graded if r.answer_grade and r.answer_grade.passed)
    ev_items = [r.evidence_grade for r in graded if r.evidence_grade and r.evidence_grade.available]
    ev_recall = (
        round(statistics.mean(e.recall for e in ev_items if e.recall is not None), 4)
        if ev_items
        else None
    )
    return {
        "total": len(items),
        "completed": len(graded),
        "errors": sum(1 for r in items if r.execution_error is not None),
        "passed": passed,
        "accuracy": round(passed / len(graded), 4) if graded else None,
        "evidence_recall": ev_recall,
    }


def aggregate_metrics(
    results: list[VariantResult],
    total_planned: int,
    *,
    pricing: PricingConfig | None = None,
    model_context_limit: int | None = None,
) -> AggregatedMetrics:
    """Aggregate scored results into overall and sliced metrics."""
    # Exclude diagnostic no-evidence controls from primary scored trials
    diagnostic_controls = sum(1 for r in results if r.is_no_evidence_control)
    effective_planned = max(0, total_planned - diagnostic_controls)
    primary = [r for r in results if not r.is_no_evidence_control]
    errors = [r for r in primary if r.execution_error is not None]
    completed = [r for r in primary if r.execution_error is None]

    # Answer accuracy over scorable answerable cases (plus unanswerable correctness separately)
    answerable_scored = [
        r
        for r in completed
        if r.answer_grade is not None
        and (
            r.abstention_grade is None
            or not r.abstention_grade.applicable
            or r.abstention_grade.false_refusal
        )
    ]
    ans_passed = sum(1 for r in answerable_scored if r.answer_grade and r.answer_grade.passed)

    fmt_items = [r for r in completed if r.format_grade is not None]
    fmt_passed = sum(1 for r in fmt_items if r.format_grade and r.format_grade.passed)

    ev_items = [r.evidence_grade for r in completed if r.evidence_grade and r.evidence_grade.available]
    unavailable_ev_count = sum(
        1
        for r in completed
        if r.evidence_grade is not None
        and not r.evidence_grade.available
        and (r.abstention_grade is None or not r.abstention_grade.applicable)
    )
    ev_prec = (
        round(statistics.mean(e.precision for e in ev_items if e.precision is not None), 4)
        if ev_items
        else None
    )
    ev_rec = (
        round(statistics.mean(e.recall for e in ev_items if e.recall is not None), 4)
        if ev_items
        else None
    )
    ev_exact = (
        RatioMetric.from_counts(
            sum(1 for e in ev_items if e.exact_set),
            len(ev_items),
        )
        if ev_items
        else None
    )

    ret_items = [r.retrieval_grade for r in completed if r.retrieval_grade and r.retrieval_grade.available]
    ret_rec = (
        round(statistics.mean(e.recall for e in ret_items if e.recall is not None), 4)
        if ret_items
        else None
    )

    unanswerable = [
        r for r in completed
        if r.abstention_grade is not None and r.abstention_grade.applicable and not r.abstention_grade.false_refusal
    ]
    correct_abstain = sum(
        1 for r in unanswerable if r.abstention_grade and r.abstention_grade.correct_abstention
    )
    unsupported = sum(
        1 for r in unanswerable if r.abstention_grade and r.abstention_grade.unsupported_answer
    )
    false_refusals = sum(
        1 for r in answerable_scored if r.abstention_grade and r.abstention_grade.false_refusal
    )

    latencies = [r.latency_ms for r in completed if r.latency_ms is not None]
    total_local_in = sum(r.local_total_input_tokens for r in primary)
    total_margin_tok = sum(r.safety_margin_tokens for r in primary)
    total_eff_in = sum(
        r.effective_input_tokens if r.effective_input_tokens else r.local_total_input_tokens
        for r in primary
    )
    safety_margin = primary[0].token_safety_margin if primary else 0.0
    rem_caps = [r.remaining_capacity_tokens for r in primary if r.remaining_capacity_tokens is not None]
    min_rem_cap = min(rem_caps) if rem_caps else None
    srv_in_vals = [r.server_input_tokens for r in completed if r.server_input_tokens is not None]
    srv_out_vals = [r.server_output_tokens for r in completed if r.server_output_tokens is not None]
    total_srv_in = sum(srv_in_vals) if srv_in_vals else None
    total_srv_out = sum(srv_out_vals) if srv_out_vals else None

    est_cost: float | None = None
    if pricing is not None and total_srv_in is not None and total_srv_out is not None:
        est_cost = round(
            (total_srv_in / 1_000_000.0) * pricing.input_per_1m_usd
            + (total_srv_out / 1_000_000.0) * pricing.output_per_1m_usd,
            6,
        )

    by_family: dict[str, list[VariantResult]] = defaultdict(list)
    by_pos: dict[str, list[VariantResult]] = defaultdict(list)
    by_len: dict[str, list[VariantResult]] = defaultdict(list)
    by_fill: dict[str, list[VariantResult]] = defaultdict(list)
    by_base_variant: dict[str, list[VariantResult]] = defaultdict(list)

    for r in primary:
        by_family[r.task_family.value].append(r)
        by_pos[f"{r.requested_position:.2f}"].append(r)
        by_len[f"{r.length_ratio:.2f}"].append(r)
        by_fill[r.filler_profile.value].append(r)
        base_key = r.variant_key.split("::trial=", 1)[0]
        by_base_variant[base_key].append(r)

    pass_at_k: RatioMetric | None = None
    flake_rate: RatioMetric | None = None
    multi_groups = [grp for grp in by_base_variant.values() if len(grp) > 1]
    if multi_groups:
        pass_k_hits = sum(
            1 for grp in multi_groups if any(g.answer_grade and g.answer_grade.passed for g in grp)
        )
        flaked = sum(
            1
            for grp in multi_groups
            if len({bool(g.answer_grade and g.answer_grade.passed) for g in grp if g.execution_error is None}) > 1
        )
        pass_at_k = RatioMetric.from_counts(pass_k_hits, len(multi_groups))
        flake_rate = RatioMetric.from_counts(flaked, len(multi_groups))

    tool_items = [r for r in completed if r.tool_policy_passed is not None]
    tool_policy_rate = (
        RatioMetric.from_counts(sum(1 for r in tool_items if r.tool_policy_passed), len(tool_items))
        if tool_items
        else None
    )

    return AggregatedMetrics(
        total_planned=effective_planned,
        total_completed=len(completed),
        total_errors=len(errors),
        coverage_ratio=round(len(completed) / effective_planned, 4) if effective_planned > 0 else 0.0,
        answer_accuracy=RatioMetric.from_counts(ans_passed, len(answerable_scored)),
        format_validity=RatioMetric.from_counts(fmt_passed, len(fmt_items)),
        evidence_precision=ev_prec,
        evidence_recall=ev_rec,
        evidence_exact_rate=ev_exact,
        retrieval_recall=ret_rec,
        unavailable_evidence_count=unavailable_ev_count,
        correct_abstention_rate=RatioMetric.from_counts(correct_abstain, len(unanswerable)),
        unsupported_answer_rate=RatioMetric.from_counts(unsupported, len(unanswerable)),
        false_refusal_rate=RatioMetric.from_counts(false_refusals, len(answerable_scored)),
        latency_p50_ms=_percentile(latencies, 0.50),
        latency_p95_ms=_percentile(latencies, 0.95),
        total_local_input_tokens=total_local_in,
        token_safety_margin=safety_margin,
        total_safety_margin_tokens=total_margin_tok,
        total_effective_input_tokens=total_eff_in,
        model_context_limit=model_context_limit,
        min_remaining_capacity_tokens=min_rem_cap,
        total_server_input_tokens=total_srv_in,
        total_server_output_tokens=total_srv_out,
        estimated_cost_usd=est_cost,
        pass_at_k_rate=pass_at_k,
        flake_rate=flake_rate,
        tool_policy_pass_rate=tool_policy_rate,
        by_task_family={k: _slice_stats(v) for k, v in sorted(by_family.items())},
        by_position={k: _slice_stats(v) for k, v in sorted(by_pos.items())},
        by_length_ratio={k: _slice_stats(v) for k, v in sorted(by_len.items())},
        by_filler={k: _slice_stats(v) for k, v in sorted(by_fill.items())},
    )
