"""Canonical JSON report serializer."""

from __future__ import annotations

import json
from pathlib import Path

from contextproof.models import (
    AggregatedMetrics,
    ComparisonSummary,
    RunManifest,
    VariantResult,
    Verdict,
)


def write_json_report(
    output_path: str | Path,
    manifest: RunManifest,
    metrics: AggregatedMetrics,
    verdict: Verdict,
    results: list[VariantResult],
    comparison: ComparisonSummary | None = None,
) -> Path:
    """Write canonical JSON report combining manifest, metrics, comparison, verdict, and results."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "manifest": manifest.model_dump(mode="json"),
        "verdict": verdict.model_dump(mode="json"),
        "metrics": metrics.model_dump(mode="json"),
        "comparison": comparison.model_dump(mode="json") if comparison else None,
        "results": [r.model_dump(mode="json") for r in results],
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target
