"""Tests for Phase 4 3-tier isolation, curated agent suite, and gated draft authoring."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from contextproof.authoring import approve_suite_cases, draft_cases_from_corpus
from contextproof.cli import app
from contextproof.errors import SecurityError, ValidationError
from contextproof.execution.isolation import stage_agent_workspace
from contextproof.models import AgentTaskSpec, CaseStatus, IsolationTier, SourceDocument
from contextproof.suite import load_suite, validate_suite


def test_three_tier_isolation_staging_and_file_assertions() -> None:
    # 1. CONTAINER_ISOLATED fails clearly when runtime unavailable
    with pytest.raises(SecurityError, match="Docker"):
        stage_agent_workspace(IsolationTier.CONTAINER_ISOLATED, runtime_probe="")

    # 2. UNSAFE_UNISOLATED requires explicit opt-in
    with pytest.raises(SecurityError, match="allow_unsafe_agent"):
        stage_agent_workspace(IsolationTier.UNSAFE_UNISOLATED, allow_unsafe_agent=False)

    unsafe_ws = stage_agent_workspace(IsolationTier.UNSAFE_UNISOLATED, allow_unsafe_agent=True)
    try:
        assert unsafe_ws.watermark == "UNISOLATED_EXECUTION"
    finally:
        unsafe_ws.cleanup()

    # 3. WORKSPACE_RESTRICTED stages fixtures and prevents path escapes
    spec = AgentTaskSpec(
        workspace_fixtures={"cfg/app.yaml": "port: 8642\n"},
        expected_files={"cfg/app.yaml": "8642", "missing.txt": "x"},
    )
    ws = stage_agent_workspace(IsolationTier.WORKSPACE_RESTRICTED, spec)
    try:
        assert (ws.workspace_dir / "cfg" / "app.yaml").exists()
        errs = ws.verify_expected_files(spec.expected_files)
        assert errs == ["missing_expected_file:missing.txt"]
        assert ws.verify_expected_files({"../escape.txt": "x"}) == ["path_escape:../escape.txt"]
    finally:
        ws.cleanup()

    bad_spec = AgentTaskSpec(workspace_fixtures={"../outside.txt": "boom"})
    with pytest.raises(SecurityError, match="escapes workspace"):
        stage_agent_workspace(IsolationTier.WORKSPACE_RESTRICTED, bad_spec)


def test_assisted_draft_provenance_and_approval_gate(tmp_path: Path) -> None:
    corpus = {
        "s1": SourceDocument(
            source_id="s1",
            title="Policy",
            content="Audit logs retained 90 days.",
            content_hash="h1",
            evidence_blocks={"e1": "90 days"},
        )
    }
    drafts = draft_cases_from_corpus(corpus, max_cases=1)
    assert len(drafts) == 1
    assert drafts[0].status == CaseStatus.DRAFT
    assert drafts[0].draft_metadata is not None
    assert drafts[0].draft_metadata["requires_human_review"] is True

    suite_path = tmp_path / "draft_suite.jsonl"
    suite_path.write_text(drafts[0].model_dump_json() + "\n", encoding="utf-8")

    # Blocked from execution until approved
    with pytest.raises(ValidationError, match="draft"):
        validate_suite(load_suite(suite_path), corpus)

    runner = CliRunner()
    res = runner.invoke(app, ["suite", "approve", "--suite", str(suite_path), "--reviewer", "aadrit"])
    assert res.exit_code == 0
    assert "Approved 1 draft test case(s)" in res.stdout

    approved_cases = load_suite(suite_path)
    assert approved_cases[0].status == CaseStatus.APPROVED
    validate_suite(approved_cases, corpus)
    assert approve_suite_cases(suite_path) == 0


def test_curated_agent_suite_validates() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    cases = load_suite(repo_root / "examples" / "agent_suite.jsonl")
    assert len(cases) == 3
    validate_suite(cases, {})
