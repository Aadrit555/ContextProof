"""Unit and CLI tests for beginner-friendly onboarding, overrides, ingest, and verdict hints."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from typer.testing import CliRunner

from contextproof import cli
from contextproof.cli import app
from contextproof.config import ModelConfig, load_config
from contextproof.corpus import load_source_manifest
from contextproof.gate.verdict import format_verdict_next_steps
from contextproof.models import Verdict, VerdictStatus
from contextproof.security import SecretRegistry
from contextproof.targets.hermes_discovery import DiscoveredTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget


def test_format_verdict_next_steps_actionable_per_status() -> None:
    v_err = Verdict(
        status=VerdictStatus.ERROR,
        exit_code=3,
        reason_codes=["EXECUTION_ERRORS_PRESENT"],
        reasons=["1 failed"],
    )
    hints_err = format_verdict_next_steps(v_err, config_flag="c.yaml")
    assert any("targets discover" in h for h in hints_err)
    assert any("--resume-failed" in h for h in hints_err)

    v_missing = Verdict(
        status=VerdictStatus.INCONCLUSIVE,
        exit_code=2,
        reason_codes=["MISSING_BASELINE"],
        reasons=["Missing baseline"],
    )
    assert any("baseline save --name main" in h for h in format_verdict_next_steps(v_missing))

    v_block = Verdict(
        status=VerdictStatus.BLOCK,
        exit_code=1,
        reason_codes=["FAMILY_FLOOR_VIOLATED:multi_hop"],
        reasons=["multi_hop < 0.5"],
    )
    hints_blk = format_verdict_next_steps(v_block, run_dir="artifacts/r1")
    assert any("artifacts/r1/report.html" in h for h in hints_blk)


def test_keyring_fallback_and_secret_scrubbing(monkeypatch) -> None:
    monkeypatch.delenv("CONTEXTPROOF_API_KEY", raising=False)
    def _fake_kr(svc: str, acct: str) -> str | None:
        return "sk-kr-test-secret-999" if (svc, acct) == ("contextproof", "model:CONTEXTPROOF_API_KEY") else None

    monkeypatch.setattr("contextproof.targets.openai_compatible.load_credential", _fake_kr)
    monkeypatch.setattr("contextproof.security.load_credential", _fake_kr)

    cfg = ModelConfig(base_url="https://api.example.com/v1", model="gpt-test")
    target = OpenAICompatibleTarget(cfg, transport=httpx.MockTransport(lambda _r: httpx.Response(200)))
    assert target._headers()["Authorization"] == "Bearer sk-kr-test-secret-999"

    class DummyRoot:
        model = cfg
        hermes = None
        application = None
        positional_profiles = {}

    reg = SecretRegistry.from_config(DummyRoot(), env={})
    assert "sk-kr-test-secret-999" not in (reg.scrub_text("leak sk-kr-test-secret-999 end") or "")


def test_init_auto_balanced_and_cli_overrides(tmp_path: Path, monkeypatch) -> None:
    runner = CliRunner()
    monkeypatch.setattr(
        "contextproof.targets.hermes_discovery.discover_local_targets",
        lambda: [
            DiscoveredTarget(
                kind="ollama",
                url="http://127.0.0.1:11434/v1",
                status="reachable",
                models=["qwen2.5:1.5b"],
            )
        ],
    )

    proj = tmp_path / "auto_proj"
    res = runner.invoke(app, ["init", "--dir", str(proj), "--auto", "--starter", "balanced"])
    assert res.exit_code == 0, res.stdout
    assert "Next steps:" in res.stdout

    cfg = load_config(proj / "contextproof.yaml")
    assert cfg.model.base_url == "http://127.0.0.1:11434/v1"
    assert cfg.model.model == "qwen2.5:1.5b"

    res_val = runner.invoke(app, ["validate", "--config", str(proj / "contextproof.yaml")])
    assert res_val.exit_code == 0
    assert "Valid: 4 cases, 4 sources" in res_val.stdout

    # Also verify minimal template (${VAR} placeholders) works with inline --base-url / --model
    min_proj = tmp_path / "min_proj"
    assert runner.invoke(app, ["init", "--dir", str(min_proj)]).exit_code == 0
    res_plan = runner.invoke(
        app,
        [
            "plan",
            "--config",
            str(min_proj / "contextproof.yaml"),
            "--base-url",
            "http://127.0.0.1:8787/v1",
            "--model",
            "inline-model",
            "--context-limit",
            "4096",
        ],
    )
    assert res_plan.exit_code == 0, res_plan.stdout
    assert "Planned requests: 6" in res_plan.stdout

    # Run end-to-end with inline overrides and mocked OpenAI response
    orig_init = OpenAICompatibleTarget.__init__

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "90"}}], "usage": {"prompt_tokens": 500, "completion_tokens": 2}},
        )

    monkeypatch.setattr(
        OpenAICompatibleTarget,
        "__init__",
        lambda self, cfg, **_kw: orig_init(self, cfg, transport=httpx.MockTransport(_mock_handler)),
    )
    res_run = runner.invoke(
        app,
        [
            "run",
            "--config",
            str(min_proj / "contextproof.yaml"),
            "--base-url",
            "https://mock.local/v1",
            "--model",
            "inline-model",
            "--context-limit",
            "2048",
        ],
    )
    assert res_run.exit_code == 0, res_run.stdout
    assert "Next:" in res_run.stdout


def test_setup_yes_and_suite_ingest(tmp_path: Path, monkeypatch) -> None:
    runner = CliRunner()
    monkeypatch.setattr(cli, "_detect_loopback_defaults", lambda: ("http://127.0.0.1:11434/v1", "qwen2.5:1.5b"))

    proj = tmp_path / "wizard_proj"
    res_setup = runner.invoke(app, ["setup", "--dir", str(proj), "--yes"])
    assert res_setup.exit_code == 0, res_setup.stdout
    assert "[OK] Created" in res_setup.stdout
    assert "Next: contextproof run" in res_setup.stdout

    docs = tmp_path / "my_docs"
    docs.mkdir()
    (docs / "runbook.md").write_text("# Gateway Runbook\n\nTimeout is 45 seconds.\n\nRetries max 2.", encoding="utf-8")
    (docs / "policy.txt").write_text("Snapshots kept for 180 days.", encoding="utf-8")
    (docs / "extra.json").write_text(json.dumps({"region": "ap-south-1"}), encoding="utf-8")

    res_ing = runner.invoke(
        app,
        ["suite", "ingest", str(docs), "--config", str(proj / "contextproof.yaml")],
    )
    assert res_ing.exit_code == 0, res_ing.stdout
    assert "Ingested 3 source document(s)" in res_ing.stdout

    corpus = load_source_manifest(proj / "corpus")
    assert set(corpus.keys()) == {"runbook", "policy", "extra"}
    assert corpus["runbook"].title == "Gateway Runbook"
    assert len(corpus["runbook"].evidence_blocks) == 3
