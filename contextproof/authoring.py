"""Gated assisted suite drafting (always saves status='draft' pending human review)."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from contextproof.errors import ValidationError
from contextproof.models import (
    AnswerContract,
    AnswerContractType,
    CaseStatus,
    Severity,
    SourceDocument,
    TaskFamily,
    TestCase,
)
from contextproof.suite import load_suite


def draft_cases_from_corpus(
    corpus: dict[str, SourceDocument],
    *,
    max_cases: int = 5,
    generator_label: str = "heuristic-draft-v1",
) -> list[TestCase]:
    """Generate unapproved TestCase drafts from corpus evidence blocks with explicit provenance."""
    drafts: list[TestCase] = []
    idx = 0
    for sid in sorted(corpus.keys()):
        doc = corpus[sid]
        for eid, snippet in sorted(doc.evidence_blocks.items()):
            idx += 1
            if idx > max_cases:
                return drafts
            preview = " ".join(snippet.strip().split())[:80]
            drafts.append(
                TestCase(
                    case_id=f"DRAFT-{idx:03d}",
                    task_family=TaskFamily.SINGLE_FACT,
                    question=f"According to {doc.title or sid}, summarize or confirm: {preview}?",
                    answerable=True,
                    answer_contract=AnswerContract(
                        type=AnswerContractType.STRING_EXACT,
                        value=snippet.strip(),
                    ),
                    status=CaseStatus.DRAFT,
                    draft_metadata={
                        "generator": generator_label,
                        "requires_human_review": True,
                        "external_upload": False,
                        "created_at": datetime.now(UTC).isoformat(),
                    },
                    required_evidence_ids=[eid],
                    source_ids=[sid],
                    severity=Severity.MEDIUM,
                    tags=["draft"],
                )
            )
    return drafts


def approve_suite_cases(
    suite_path: str | Path,
    *,
    case_ids: list[str] | None = None,
    reviewer: str = "operator",
) -> int:
    """Promote reviewed 'draft' cases to 'approved' in JSONL and return updated count."""
    path = Path(suite_path)
    cases = load_suite(path)
    target_ids = set(case_ids) if case_ids else None
    updated = 0
    out_lines: list[str] = []
    for case in cases:
        if case.status == CaseStatus.DRAFT and (target_ids is None or case.case_id in target_ids):
            case.status = CaseStatus.APPROVED
            meta = dict(case.draft_metadata or {})
            meta["approved_by"] = reviewer
            meta["approved_at"] = datetime.now(UTC).isoformat()
            meta["requires_human_review"] = False
            case.draft_metadata = meta
            updated += 1
        out_lines.append(json.dumps(case.model_dump(mode="json")))
    if target_ids:
        known = {c.case_id for c in cases}
        missing = target_ids - known
        if missing:
            raise ValidationError(f"Unknown case_id(s) for approval: {sorted(missing)}")
    path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return updated


def _split_evidence_blocks(text: str, source_id: str, max_chars: int = 1200) -> dict[str, str]:
    """Split raw document text into clean non-empty evidence blocks."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text.strip()) if p.strip()]
    if not paragraphs:
        return {}
    blocks: dict[str, str] = {}
    idx = 0
    for para in paragraphs:
        if len(para) <= max_chars:
            idx += 1
            blocks[f"{source_id}-b{idx}"] = para
        else:
            for start in range(0, len(para), max_chars):
                chunk = para[start : start + max_chars].strip()
                if chunk:
                    idx += 1
                    blocks[f"{source_id}-b{idx}"] = chunk
    return blocks


def ingest_corpus_directory(
    source_dir: str | Path,
    output_manifest: str | Path,
    *,
    append: bool = False,
) -> list[SourceDocument]:
    """Convert .md/.txt/.json files in source_dir into a ContextProof corpus manifest.json."""
    src_root = Path(source_dir)
    if not src_root.exists() or not src_root.is_dir():
        raise ValidationError(f"Source folder does not exist: {src_root}")

    out_path = Path(output_manifest)
    docs_by_id: dict[str, SourceDocument] = {}
    if append and out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
            if isinstance(existing, list):
                for item in existing:
                    doc = SourceDocument.model_validate(item)
                    docs_by_id[doc.source_id] = doc
        except Exception as exc:
            raise ValidationError(f"Failed reading existing manifest {out_path}: {exc}") from exc

    files = sorted(
        p
        for p in src_root.rglob("*")
        if p.is_file()
        and p.suffix.lower() in {".md", ".txt", ".json"}
        and p.resolve() != out_path.resolve()
    )
    if not files:
        raise ValidationError(f"No .md, .txt, or .json documents found in {src_root}")

    added: list[SourceDocument] = []
    for fpath in files:
        rel = fpath.relative_to(src_root).with_suffix("")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", "-".join(rel.parts)).strip("-").lower()
        if not slug:
            slug = f"doc-{len(docs_by_id) + 1}"

        if fpath.suffix.lower() == ".json":
            try:
                raw_json = json.loads(fpath.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ValidationError(f"Invalid JSON document {fpath}: {exc}") from exc
            entries = raw_json if isinstance(raw_json, list) else [raw_json]
            for idx, entry in enumerate(entries, start=1):
                if isinstance(entry, dict) and "content" in entry and "source_id" in entry:
                    payload = dict(entry)
                    payload.setdefault("title", payload["source_id"])
                    payload.setdefault(
                        "content_hash",
                        hashlib.sha256(str(payload["content"]).encode("utf-8")).hexdigest(),
                    )
                    if not payload.get("evidence_blocks"):
                        payload["evidence_blocks"] = _split_evidence_blocks(
                            str(payload["content"]), str(payload["source_id"])
                        )
                    doc = SourceDocument.model_validate(payload)
                else:
                    raw_text = json.dumps(entry, indent=2)
                    sid = slug if len(entries) == 1 else f"{slug}-{idx}"
                    doc = SourceDocument(
                        source_id=sid,
                        title=fpath.name,
                        content=raw_text,
                        content_hash=hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
                        evidence_blocks=_split_evidence_blocks(raw_text, sid),
                    )
                docs_by_id[doc.source_id] = doc
                added.append(doc)
            continue

        content = fpath.read_text(encoding="utf-8").strip()
        if not content:
            continue
        first_line = content.splitlines()[0].strip()
        title = first_line.lstrip("# ").strip() if first_line.startswith("#") else fpath.stem
        sid = slug
        if sid in docs_by_id and not append:
            sid = f"{slug}-{len(docs_by_id) + 1}"
        doc = SourceDocument(
            source_id=sid,
            title=title or sid,
            content=content,
            content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            evidence_blocks=_split_evidence_blocks(content, sid),
        )
        docs_by_id[doc.source_id] = doc
        added.append(doc)

    if not added:
        raise ValidationError(f"All files in {src_root} were empty")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = [docs_by_id[k].model_dump(mode="json") for k in sorted(docs_by_id)]
    out_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")
    return added
