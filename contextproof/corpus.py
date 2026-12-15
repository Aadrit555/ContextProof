"""Corpus loading and SHA-256 provenance verification."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from contextproof.errors import ValidationError
from contextproof.models import SourceDocument


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_source_manifest(corpus_dir: str | Path) -> dict[str, SourceDocument]:
    """Load all source documents from corpus_dir (manifest.json or *.json/*.txt/*.md)."""
    cdir = Path(corpus_dir)
    if not cdir.exists() or not cdir.is_dir():
        raise ValidationError(f"Corpus directory does not exist: {cdir}")

    sources: dict[str, SourceDocument] = {}
    manifest_path = cdir / "manifest.json"
    if manifest_path.exists():
        try:
            entries = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Invalid manifest.json in {cdir}: {exc}") from exc
        if not isinstance(entries, list):
            raise ValidationError(f"manifest.json in {cdir} must contain a JSON array")
        for idx, item in enumerate(entries):
            doc = _parse_source_entry(item, cdir, idx)
            if doc.source_id in sources:
                raise ValidationError(f"Duplicate source_id '{doc.source_id}' in {cdir}")
            sources[doc.source_id] = doc
        return sources

    for path in sorted(cdir.glob("*.json")):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Invalid source JSON {path}: {exc}") from exc
        doc = _parse_source_entry(item, cdir, 0)
        if doc.source_id in sources:
            raise ValidationError(f"Duplicate source_id '{doc.source_id}' in {cdir}")
        sources[doc.source_id] = doc

    if not sources:
        raise ValidationError(f"No source documents found in {cdir}")
    return sources


def _parse_source_entry(item: Any, cdir: Path, idx: int) -> SourceDocument:
    if not isinstance(item, dict):
        raise ValidationError(f"Source entry #{idx} must be an object")
    source_id = item.get("source_id")
    if not source_id or not isinstance(source_id, str):
        raise ValidationError(f"Source entry #{idx} missing string source_id")

    content = item.get("content")
    if content is None and "file" in item:
        file_path = cdir / str(item["file"])
        if not file_path.exists():
            raise ValidationError(f"Source '{source_id}' references missing file: {file_path}")
        content = file_path.read_text(encoding="utf-8")
    if not isinstance(content, str) or not content.strip():
        raise ValidationError(f"Source '{source_id}' has empty content")

    computed_hash = _sha256_text(content)
    declared_hash = item.get("content_hash")
    if declared_hash and declared_hash != computed_hash:
        raise ValidationError(
            f"Content hash mismatch for '{source_id}': expected {declared_hash}, got {computed_hash}"
        )

    evidence_blocks = item.get("evidence_blocks") or {}
    if not isinstance(evidence_blocks, dict):
        raise ValidationError(f"Source '{source_id}' evidence_blocks must be a mapping")
    for eid, snippet in evidence_blocks.items():
        if not isinstance(snippet, str) or snippet not in content:
            raise ValidationError(
                f"Evidence block '{eid}' not found verbatim in source '{source_id}'"
            )

    return SourceDocument(
        source_id=source_id,
        title=str(item.get("title") or source_id),
        content=content,
        content_hash=computed_hash,
        effective_date=item.get("effective_date"),
        revision=item.get("revision"),
        evidence_blocks=evidence_blocks,
        metadata=item.get("metadata") or {},
    )


def load_source(corpus_dir: str | Path, source_id: str) -> SourceDocument:
    """Load a single source document by source_id."""
    sources = load_source_manifest(corpus_dir)
    if source_id not in sources:
        raise ValidationError(f"Unknown source_id: {source_id}")
    return sources[source_id]


def hash_sources(sources: dict[str, SourceDocument]) -> str:
    """Compute a deterministic corpus hash from sorted source_id -> content_hash pairs."""
    pairs = {sid: sources[sid].content_hash for sid in sorted(sources)}
    return hashlib.sha256(json.dumps(pairs, sort_keys=True).encode("utf-8")).hexdigest()
