"""Versioned JSON baseline persistence and compatibility verification."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from contextproof.errors import StorageError
from contextproof.models import AggregatedMetrics, RunManifest, VariantResult


class BaselineArtifact(BaseModel):
    schema_version: str = "1.0"
    manifest: RunManifest
    metrics: AggregatedMetrics
    results: list[VariantResult]


def save_baseline(
    path: str | Path,
    manifest: RunManifest,
    metrics: AggregatedMetrics,
    results: list[VariantResult],
) -> Path:
    """Save a canonical baseline JSON artifact."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    artifact = BaselineArtifact(manifest=manifest, metrics=metrics, results=results)
    target.write_text(artifact.model_dump_json(indent=2), encoding="utf-8")
    return target


def load_baseline(path: str | Path) -> BaselineArtifact:
    """Load and validate a saved baseline JSON artifact."""
    src = Path(path)
    if not src.exists():
        raise StorageError(f"Baseline file not found: {src}")
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
        return BaselineArtifact.model_validate(data)
    except Exception as exc:
        raise StorageError(f"Invalid baseline artifact {src}: {exc}") from exc


def check_compatibility(
    baseline: RunManifest,
    candidate: RunManifest,
    expected_changes: list[str] | None = None,
) -> tuple[bool, list[str]]:
    """Verify baseline and candidate can be validly compared."""
    reasons: list[str] = []
    allowed = {c.casefold() for c in (expected_changes or [])}

    if baseline.grader_version != candidate.grader_version:
        reasons.append(
            f"Grader version mismatch: baseline={baseline.grader_version}, "
            f"candidate={candidate.grader_version}"
        )
    if baseline.suite_hash != candidate.suite_hash and "suite" not in allowed:
        reasons.append("Suite hash mismatch (not declared in expected_changes)")
    if baseline.corpus_hash != candidate.corpus_hash and "corpus" not in allowed:
        reasons.append("Corpus hash mismatch (not declared in expected_changes)")
    if baseline.target_mode != candidate.target_mode and "target_mode" not in allowed:
        reasons.append(
            f"Target mode mismatch: baseline={baseline.target_mode}, "
            f"candidate={candidate.target_mode}"
        )
    return len(reasons) == 0, reasons
