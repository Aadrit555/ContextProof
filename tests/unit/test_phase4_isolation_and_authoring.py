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


def test_build_container_command_and_cli_suite_draft(tmp_path: Path) -> None:
    from contextproof.execution.isolation import build_container_command

    cmd = build_container_command("docker", tmp_path, command=["pytest", "-q"])
    assert cmd[:6] == ["docker", "run", "--rm", "--read-only", "--network=none", "-v"]
    assert cmd[-2:] == ["pytest", "-q"]

    ws = stage_agent_workspace(
        IsolationTier.CONTAINER_ISOLATED,
        runtime_probe="docker",
    )
    try:
        assert ws.container_runtime == "docker"
        assert ws.container_command[:5] == ["docker", "run", "--rm", "--read-only", "--network=none"]
        assert any("container isolation" in w.lower() for w in ws.warnings)
    finally:
        ws.cleanup()

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    doc_path = corpus_dir / "policy.txt"
    doc_path.write_text("All secrets expire in 30 days.", encoding="utf-8")
    (corpus_dir / "manifest.json").write_text(
        '[{"source_id": "s1", "title": "Policy", "file": "policy.txt", '
        '"evidence_blocks": {"e1": "All secrets expire in 30 days."}}]',
        encoding="utf-8",
    )
    cfg_path = tmp_path / "contextproof.yaml"
    cfg_path.write_text(
        "project:\n  name: draft-cli\n"
        "suite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: http://127.0.0.1:11434/v1\n  model: test\n",
        encoding="utf-8",
    )
    runner = CliRunner()
    res = runner.invoke(app, ["suite", "draft", "--config", str(cfg_path), "--max-cases", "1"])
    assert res.exit_code == 0, res.stdout
    assert "Generated 1 draft test case(s)" in res.stdout
    drafts = load_suite(tmp_path / "suite.jsonl")
    assert len(drafts) == 1
    assert drafts[0].status == CaseStatus.DRAFT

