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
    base_tok = (baseline.tokenizer.backend, baseline.tokenizer.name, baseline.tokenizer.revision)
    cand_tok = (candidate.tokenizer.backend, candidate.tokenizer.name, candidate.tokenizer.revision)
    if base_tok != cand_tok and "tokenizer" not in allowed:
        reasons.append(
            f"Tokenizer mismatch (not declared in expected_changes): "
            f"baseline={base_tok}, candidate={cand_tok}"
        )
    if (
        baseline.context_limit is not None
        and candidate.context_limit is not None
        and baseline.context_limit != candidate.context_limit
        and "context_limit" not in allowed
    ):
        reasons.append(
            f"Context limit mismatch (not declared in expected_changes): "
            f"baseline={baseline.context_limit}, candidate={candidate.context_limit}"
        )
    if (
        baseline.generation_params
        and candidate.generation_params
        and baseline.generation_params != candidate.generation_params
        and "generation" not in allowed
    ):
        reasons.append("Generation parameters mismatch (not declared in expected_changes)")
    if baseline.execution_mode != candidate.execution_mode and "execution_mode" not in allowed:
        reasons.append(
            f"Execution mode mismatch: baseline={baseline.execution_mode.value}, "
            f"candidate={candidate.execution_mode.value}"
        )
    if (
        baseline.prompt_template_hash
        and candidate.prompt_template_hash
        and baseline.prompt_template_hash != candidate.prompt_template_hash
        and "prompt" not in allowed
        and "suite" not in allowed
    ):
        reasons.append("Prompt template mismatch (not declared in expected_changes)")
    if baseline.model_id != candidate.model_id and "model" not in allowed:
        reasons.append(
            f"Model mismatch (not declared in expected_changes): "
            f"baseline={baseline.model_id}, candidate={candidate.model_id}"
        )
    if (
        baseline.model_revision != candidate.model_revision
        and "model" not in allowed
        and "model_revision" not in allowed
    ):
        reasons.append(
            f"Model revision mismatch (not declared in expected_changes): "
            f"baseline={baseline.model_revision}, candidate={candidate.model_revision}"
        )
    if (
        baseline.endpoint_identity != candidate.endpoint_identity
        and "model" not in allowed
        and "endpoint" not in allowed
    ):
        reasons.append(
            f"Endpoint identity mismatch (not declared in expected_changes): "
            f"baseline={baseline.endpoint_identity}, candidate={candidate.endpoint_identity}"
        )
    base_srv = (baseline.served_provider, baseline.served_model)
    cand_srv = (candidate.served_provider, candidate.served_model)
    if (
        any(base_srv)
        and any(cand_srv)
        and base_srv != cand_srv
        and "model" not in allowed
        and "runtime" not in allowed
    ):
        reasons.append(
            f"RUNTIME_MODEL_DRIFT: baseline served={base_srv}, candidate served={cand_srv}"
        )
    return len(reasons) == 0, reasons
