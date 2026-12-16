"""Unit tests for HTML/JSON/JUnit reporting and RoPE vs YaRN positional comparison."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from contextproof.config import (
    ContextProofConfig,
    GateConfig,
    ModelConfig,
    PositionalProfileConfig,
    ProjectConfig,
    SuiteConfig,
)
from contextproof.errors import ConfigError
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.gate.policy import evaluate_policy
from contextproof.models import (
    AnswerContract,
    AnswerContractType,
    FillerProfile,
    RunManifest,
    RunPlan,
    RunStatus,
    Severity,
    TaskFamily,
    TestCase,
    TokenizerIdentity,
    VariantResult,
)
from contextproof.positional.comparison import compare_positional_profiles
from contextproof.positional.profiles import load_positional_profiles, validate_profile_pair
from contextproof.reporting.html_report import write_html_report
from contextproof.reporting.json_report import write_json_report
from contextproof.reporting.junit import write_junit_report


def _case(cid: str = "SF-1") -> TestCase:
    return TestCase(
        case_id=cid,
        task_family=TaskFamily.SINGLE_FACT,
        question="q?",
        answerable=True,
        answer_contract=AnswerContract(type=AnswerContractType.INTEGER, value=45),
        required_evidence_ids=["e1"],
        source_ids=["s1"],
        severity=Severity.HIGH,
    )


def _res(
    vkey: str,
    ans: str | None,
    *,
    err: str | None = None,
    prof: str | None = None,
    ctrl: bool = False,
) -> VariantResult:
    return VariantResult(
        run_id="r1",
        variant_key=vkey,
        case_id="SF-1",
        task_family=TaskFamily.SINGLE_FACT,
        severity=Severity.HIGH,
        gold_contract_hash="g1",
        target_tokens=500,
        actual_context_tokens=450,
        local_total_input_tokens=480,
        length_ratio=0.50,
        requested_position=0.50,
        filler_profile=FillerProfile.NEUTRAL,
        is_no_evidence_control=ctrl,
        positional_profile_name=prof,
        execution_error=err,
        raw_answer=ans,
        latency_ms=15.0,
        timestamp="2026-12-16T00:00:00Z",
    )


def test_reports_render_html_json_and_junit_statuses(tmp_path: Path) -> None:
    cases = {"SF-1": _case()}
    r_ok = _res("SF-1::ok", "45")
    r_fail = _res("SF-1::fail", "<script>alert(1)</script>")
    r_err = _res("SF-1::err", None, err="TransportError: crashed")
    r_ctrl = _res("SF-1::ctrl", "insufficient evidence", ctrl=True)
    results = grade_results([r_ok, r_fail, r_err, r_ctrl], cases)

    metrics = aggregate_metrics(results, total_planned=4, model_context_limit=4096)
    verdict = evaluate_policy(metrics, None, GateConfig())
    tok = TokenizerIdentity(backend="tiktoken", name="cl100k_base")
    manifest = RunManifest(
        run_id="r1",
        created_at="2026-12-16T00:00:00Z",
        status=RunStatus.FAILED,
        config_hash="c",
        suite_hash="s",
        corpus_hash="co",
        model_id="m1",
        tokenizer=tok,
        context_limit=4096,
        endpoint_identity="mock",
    )
    plan = RunPlan(
        plan_id="p1",
        profile_name="pr-smoke",
        created_at="2026-12-16T00:00:00Z",
        config_hash="c",
        suite_hash="s",
        corpus_hash="co",
        tokenizer=tok,
        model_context_limit=4096,
        variants=[],
        total_requests=3,
        estimated_input_tokens=1440,
        estimated_output_tokens=768,
    )

    html_p = write_html_report(tmp_path / "r.html", manifest, plan, metrics, verdict, results)
    html_txt = html_p.read_text(encoding="utf-8")
    assert "ContextProof Evaluation Report" in html_txt
    assert "<script>alert(1)</script>" not in html_txt  # Jinja2 autoescape active!

    json_p = write_json_report(tmp_path / "s.json", manifest, metrics, verdict, results)
    assert json.loads(json_p.read_text(encoding="utf-8"))["verdict"]["status"] == "ERROR"

    junit_p = write_junit_report(tmp_path / "j.xml", manifest, results, verdict)
    root = ET.fromstring(junit_p.read_text(encoding="utf-8"))
    assert int(root.attrib["tests"]) == 4
    assert int(root.attrib["failures"]) == 1
    assert int(root.attrib["errors"]) == 1
    assert len(root.findall(".//skipped")) == 1


def test_positional_profiles_validation_and_comparison() -> None:
    p_native = PositionalProfileConfig(
        name="native", rope_type="native", base_url="http://a/v1", model="llama-8b", tokenizer="hf:llama"
    )
    p_yarn = PositionalProfileConfig(
        name="yarn", rope_type="yarn", base_url="http://b/v1", model="llama-8b-yarn", tokenizer="hf:other"
    )
    cfg = ContextProofConfig(
        project=ProjectConfig(name="pos"),
        suite=SuiteConfig(path="s.jsonl", corpus_dir="c"),
        model=ModelConfig(),
        positional_profiles={"native": p_native, "yarn": p_yarn},
    )
    a, b = load_positional_profiles(cfg)
    warnings = validate_profile_pair(a, b)
    assert any("Checkpoint mismatch" in w for w in warnings)
    assert any("Tokenizer mismatch" in w for w in warnings)
    assert any("user-declared only" in w for w in warnings)

    with pytest.raises(ConfigError, match="distinct"):
        load_positional_profiles(cfg, "native", "native")

    cases = {"SF-1": _case()}
    r_a = _res("native::SF-1::len=0.50", "45", prof="native")
    r_b = _res("yarn::SF-1::len=0.50", "99", prof="yarn")
    grade_results([r_a, r_b], cases)
    summary = compare_positional_profiles([r_a, r_b], "native", "yarn")
    assert summary["paired_variants"] == 1
    assert summary["native_accuracy"] == 1.0
    assert summary["yarn_accuracy"] == 0.0
    assert summary["accuracy_delta_b_minus_a"] == -1.0
