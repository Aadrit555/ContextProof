"""Gated assisted suite drafting (always saves status='draft' pending human review)."""

from __future__ import annotations

import json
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
