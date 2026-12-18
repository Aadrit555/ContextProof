"""Paired baseline-versus-candidate comparison."""

from __future__ import annotations

from collections import defaultdict

from contextproof.comparison.baseline import BaselineArtifact, check_compatibility
from contextproof.models import (
    AggregatedMetrics,
    ComparisonSummary,
    FamilyComparisonDelta,
    PairedDelta,
    RunManifest,
    Severity,
    VariantResult,
)


def pair_results(
    baseline_results: list[VariantResult],
    candidate_results: list[VariantResult],
) -> tuple[list[tuple[VariantResult, VariantResult]], int, int]:
    """Pair results by (variant_key, gold_contract_hash)."""
    base_map = {
        (r.variant_key, r.gold_contract_hash): r
        for r in baseline_results
        if not r.is_no_evidence_control
    }
    cand_map = {
        (r.variant_key, r.gold_contract_hash): r
        for r in candidate_results
        if not r.is_no_evidence_control
    }

    common_keys = sorted(set(base_map.keys()) & set(cand_map.keys()))
    pairs = [(base_map[k], cand_map[k]) for k in common_keys]
    unmatched_base = len(base_map) - len(common_keys)
    unmatched_cand = len(cand_map) - len(common_keys)
    return pairs, unmatched_base, unmatched_cand


def calculate_deltas(
    baseline: BaselineArtifact,
    candidate_manifest: RunManifest,
    candidate_metrics: AggregatedMetrics,
    candidate_results: list[VariantResult],
    *,
    expected_changes: list[str] | None = None,
) -> ComparisonSummary:
    """Compare candidate against baseline using paired variant keys."""
    compatible, reasons = check_compatibility(
        baseline.manifest, candidate_manifest, expected_changes=expected_changes
    )
    pairs, unmatched_base, unmatched_cand = pair_results(baseline.results, candidate_results)

    if not compatible or not pairs:
        if compatible and not pairs:
            reasons.append("No matching paired variants between baseline and candidate")
        return ComparisonSummary(
            compatible=False,
            incompatibility_reasons=reasons,
            baseline_run_id=baseline.manifest.run_id,
            candidate_run_id=candidate_manifest.run_id,
            paired_count=len(pairs),
            unmatched_baseline_count=unmatched_base,
            unmatched_candidate_count=unmatched_cand,
        )

    regressions: list[PairedDelta] = []
    critical_regressions: list[str] = []
    family_pairs: dict[str, list[tuple[VariantResult, VariantResult, bool, bool]]] = defaultdict(list)

    for b, c in pairs:
        b_pass = b.answer_grade.passed if b.answer_grade else None
        c_pass = c.answer_grade.passed if c.answer_grade else None
        regressed = (b_pass is True) and (c_pass is False)
        improved = (b_pass is False) and (c_pass is True)
        if b_pass is not None and c_pass is not None:
            family_pairs[c.task_family.value].append((b, c, regressed, improved))
        b_rec = b.evidence_grade.recall if b.evidence_grade and b.evidence_grade.available else None
        c_rec = c.evidence_grade.recall if c.evidence_grade and c.evidence_grade.available else None
        lat_delta = (
            round(c.latency_ms - b.latency_ms, 2)
            if (c.latency_ms is not None and b.latency_ms is not None)
            else None
        )
        delta = PairedDelta(
            variant_key=c.variant_key,
            case_id=c.case_id,
            baseline_passed=b_pass,
            candidate_passed=c_pass,
            regressed=regressed,
            improved=improved,
            baseline_evidence_recall=b_rec,
            candidate_evidence_recall=c_rec,
            latency_delta_ms=lat_delta,
        )
        if regressed:
            regressions.append(delta)
            if c.severity == Severity.CRITICAL:
                critical_regressions.append(c.variant_key)

    per_family_deltas: dict[str, FamilyComparisonDelta] = {}
    for family, items in sorted(family_pairs.items()):
        n_fam = len(items)
        b_acc = round(sum(1 for b, _, _, _ in items if b.answer_grade and b.answer_grade.passed) / n_fam, 4)
        c_acc = round(sum(1 for _, c, _, _ in items if c.answer_grade and c.answer_grade.passed) / n_fam, 4)
        per_family_deltas[family] = FamilyComparisonDelta(
            family=family,
            paired_count=n_fam,
            baseline_accuracy=b_acc,
            candidate_accuracy=c_acc,
            accuracy_delta=round(c_acc - b_acc, 4),
            regressed_count=sum(1 for _, _, reg, _ in items if reg),
            improved_count=sum(1 for _, _, _, imp in items if imp),
        )

    acc_delta: float | None = None
    if (
        baseline.metrics.answer_accuracy.value is not None
        and candidate_metrics.answer_accuracy.value is not None
    ):
        acc_delta = round(
            candidate_metrics.answer_accuracy.value - baseline.metrics.answer_accuracy.value,
            4,
        )

    ev_delta: float | None = None
    if (
        baseline.metrics.evidence_recall is not None
        and candidate_metrics.evidence_recall is not None
    ):
        ev_delta = round(
            candidate_metrics.evidence_recall - baseline.metrics.evidence_recall,
            4,
        )

    return ComparisonSummary(
        compatible=True,
        incompatibility_reasons=[],
        baseline_run_id=baseline.manifest.run_id,
        candidate_run_id=candidate_manifest.run_id,
        paired_count=len(pairs),
        unmatched_baseline_count=unmatched_base,
        unmatched_candidate_count=unmatched_cand,
        accuracy_delta=acc_delta,
        evidence_recall_delta=ev_delta,
        per_family_deltas=per_family_deltas,
        regressions=regressions,
        critical_regressions=critical_regressions,
    )
