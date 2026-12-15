"""Paired comparison across two positional profiles (e.g. native RoPE vs. YaRN)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from contextproof.models import VariantResult


def compare_positional_profiles(
    results: list[VariantResult],
    profile_a_name: str,
    profile_b_name: str,
) -> dict[str, Any]:
    """Pair results between profile_a and profile_b by underlying case/length/position/filler."""
    a_map: dict[str, VariantResult] = {}
    b_map: dict[str, VariantResult] = {}

    for r in results:
        if r.is_no_evidence_control:
            continue
        base_key = r.variant_key
        if r.positional_profile_name and base_key.startswith(f"{r.positional_profile_name}::"):
            base_key = base_key[len(r.positional_profile_name) + 2 :]
        if r.positional_profile_name == profile_a_name:
            a_map[base_key] = r
        elif r.positional_profile_name == profile_b_name:
            b_map[base_key] = r

    common = sorted(set(a_map.keys()) & set(b_map.keys()))
    by_length: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"a_pass": 0, "b_pass": 0, "total": 0}
    )

    a_passed = 0
    b_passed = 0
    for k in common:
        ra = a_map[k]
        rb = b_map[k]
        pa = bool(ra.answer_grade and ra.answer_grade.passed and ra.execution_error is None)
        pb = bool(rb.answer_grade and rb.answer_grade.passed and rb.execution_error is None)
        a_passed += int(pa)
        b_passed += int(pb)
        lk = f"{ra.length_ratio:.2f}"
        by_length[lk]["total"] += 1
        by_length[lk]["a_pass"] += int(pa)
        by_length[lk]["b_pass"] += int(pb)

    length_summary = {}
    for lk, counts in sorted(by_length.items()):
        tot = counts["total"]
        length_summary[lk] = {
            "total": tot,
            f"{profile_a_name}_accuracy": round(counts["a_pass"] / tot, 4) if tot else None,
            f"{profile_b_name}_accuracy": round(counts["b_pass"] / tot, 4) if tot else None,
        }

    n = len(common)
    return {
        "profile_a": profile_a_name,
        "profile_b": profile_b_name,
        "paired_variants": n,
        f"{profile_a_name}_accuracy": round(a_passed / n, 4) if n else None,
        f"{profile_b_name}_accuracy": round(b_passed / n, 4) if n else None,
        "accuracy_delta_b_minus_a": round((b_passed - a_passed) / n, 4) if n else None,
        "by_length_ratio": length_summary,
    }
