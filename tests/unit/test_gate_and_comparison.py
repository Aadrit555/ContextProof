"""Unit tests for baseline comparison and gate verdict semantics (0/1/2/3)."""

from __future__ import annotations

from pathlib import Path

from contextproof.comparison.baseline import load_baseline, save_baseline
from contextproof.comparison.paired import calculate_deltas
from contextproof.config import GateConfig
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.gate.policy import evaluate_policy
from contextproof.models import (
    AnswerContract,
    AnswerContractType,
    FillerProfile,
    RunManifest,
    RunStatus,
    Severity,
    TaskFamily,
    TestCase,
    TokenizerIdentity,
    VariantResult,
    VerdictStatus,
)


def _make_manifest(
    run_id: str,
    suite_hash: str = "sh1",
    *,
    tokenizer_name: str = "cl100k_base",
    context_limit: int = 16384,
    model_id: str = "test-model",
    generation_params: dict | None = None,
) -> RunManifest:
    return RunManifest(
        run_id=run_id,
        created_at="2026-12-15T00:00:00Z",
        status=RunStatus.COMPLETED,
        config_hash="ch1",
        suite_hash=suite_hash,
        corpus_hash="coh1",
        model_id=model_id,
        tokenizer=TokenizerIdentity(backend="tiktoken", name=tokenizer_name),
        context_limit=context_limit,
        generation_params=generation_params or {"temperature": 0.0, "max_tokens": 256},
        endpoint_identity="mock",
    )


def _make_case() -> TestCase:
    return TestCase(
        case_id="SF-001",
        task_family=TaskFamily.SINGLE_FACT,
        question="timeout?",
        answerable=True,
        answer_contract=AnswerContract(type=AnswerContractType.INTEGER, value=45),
        required_evidence_ids=["gw-timeout"],
        source_ids=["arch-gateway-v1"],
        severity=Severity.CRITICAL,
    )


def _make_result(run_id: str, answer: str | None, error: str | None = None) -> VariantResult:
    return VariantResult(
        run_id=run_id,
        variant_key="SF-001::len=0.50::pos=0.50::fill=neutral",
        case_id="SF-001",
        task_family=TaskFamily.SINGLE_FACT,
        severity=Severity.CRITICAL,
        gold_contract_hash="g1",
        target_tokens=500,
        actual_context_tokens=480,
        local_total_input_tokens=520,
        length_ratio=0.50,
        requested_position=0.50,
        filler_profile=FillerProfile.NEUTRAL,
        execution_error=error,
        raw_answer=answer,
        latency_ms=12.5,
        timestamp="2026-12-15T00:00:01Z",
    )


def test_gate_pass_block_inconclusive_error(tmp_path: Path) -> None:
    case = _make_case()
    cases_by_id = {case.case_id: case}
    policy = GateConfig()

    base_manifest = _make_manifest("base-1")
    base_res = grade_results([_make_result("base-1", "45")], cases_by_id)
    base_metrics = aggregate_metrics(base_res, total_planned=1)
    bpath = save_baseline(tmp_path / "base.json", base_manifest, base_metrics, base_res)
    base_art = load_baseline(bpath)

    # 1. PASS (exit 0)
    cand_pass_res = grade_results([_make_result("cand-pass", "45")], cases_by_id)
    cand_pass_metrics = aggregate_metrics(cand_pass_res, total_planned=1)
    comp_pass = calculate_deltas(base_art, _make_manifest("cand-pass"), cand_pass_metrics, cand_pass_res)
    v_pass = evaluate_policy(cand_pass_metrics, comp_pass, policy, baseline_expected=True)
    assert v_pass.status == VerdictStatus.PASS
    assert v_pass.exit_code == 0

    # 2. BLOCK on deliberate regression (exit 1)
    cand_fail_res = grade_results([_make_result("cand-fail", "99")], cases_by_id)
    cand_fail_metrics = aggregate_metrics(cand_fail_res, total_planned=1)
    comp_fail = calculate_deltas(base_art, _make_manifest("cand-fail"), cand_fail_metrics, cand_fail_res)
    v_block = evaluate_policy(cand_fail_metrics, comp_fail, policy, baseline_expected=True)
    assert v_block.status == VerdictStatus.BLOCK
    assert v_block.exit_code == 1

    # 3. INCONCLUSIVE on incompatible baseline or missing baseline (exit 2)
    comp_incompat = calculate_deltas(
        base_art, _make_manifest("cand-incompat", suite_hash="different"), cand_pass_metrics, cand_pass_res
    )
    v_inc = evaluate_policy(cand_pass_metrics, comp_incompat, policy, baseline_expected=True)
    assert v_inc.status == VerdictStatus.INCONCLUSIVE
    assert v_inc.exit_code == 2

    v_missing = evaluate_policy(cand_pass_metrics, None, policy, baseline_expected=True)
    assert v_missing.status == VerdictStatus.INCONCLUSIVE
    assert v_missing.exit_code == 2

    # 4. ERROR on transport/execution failure (exit 3)
    err_res = grade_results([_make_result("cand-err", None, error="TransportError: timeout")], cases_by_id)
    err_metrics = aggregate_metrics(err_res, total_planned=1)
    v_err = evaluate_policy(err_metrics, None, policy)
    assert v_err.status == VerdictStatus.ERROR
    assert v_err.exit_code == 3

    # 5. Compatibility checks catch accidental tokenizer/context_limit/generation/model drift
    comp_tok = calculate_deltas(
        base_art,
        _make_manifest("cand-tok", tokenizer_name="o200k_base"),
        cand_pass_metrics,
        cand_pass_res,
    )
    assert comp_tok.compatible is False
    assert any("Tokenizer mismatch" in r for r in comp_tok.incompatibility_reasons)

    comp_ctx = calculate_deltas(
        base_art,
        _make_manifest("cand-ctx", context_limit=8192),
        cand_pass_metrics,
        cand_pass_res,
    )
    assert comp_ctx.compatible is False
    assert any("Context limit mismatch" in r for r in comp_ctx.incompatibility_reasons)

    comp_gen = calculate_deltas(
        base_art,
        _make_manifest("cand-gen", generation_params={"temperature": 0.7, "max_tokens": 256}),
        cand_pass_metrics,
        cand_pass_res,
    )
    assert comp_gen.compatible is False
    assert any("Generation parameters mismatch" in r for r in comp_gen.incompatibility_reasons)

    # Intentional model change succeeds when declared in expected_changes
    comp_model_ok = calculate_deltas(
        base_art,
        _make_manifest("cand-model", model_id="new-model"),
        cand_pass_metrics,
        cand_pass_res,
        expected_changes=["model"],
    )
    assert comp_model_ok.compatible is True


def test_gate_per_family_floor_and_advisory_mode() -> None:
    case = _make_case()
    cases_by_id = {case.case_id: case}
    fail_res = grade_results([_make_result("cand-fam", "99")], cases_by_id)
    fail_metrics = aggregate_metrics(fail_res, total_planned=1)

    fam_policy = GateConfig(
        per_family_min_accuracy={"single_fact": 0.8},
        advisory_mode=True,
    )
    v = evaluate_policy(fail_metrics, None, fam_policy)
    assert v.status == VerdictStatus.BLOCK
    assert v.exit_code == 1
    assert v.advisory_mode is True
    assert "FAMILY_FLOOR_VIOLATED:single_fact" in v.reason_codes
