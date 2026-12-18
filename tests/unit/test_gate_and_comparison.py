"""Unit tests for baseline comparison and gate verdict semantics (0/1/2/3)."""

from __future__ import annotations

from pathlib import Path

from contextproof.comparison.baseline import load_baseline, save_baseline
from contextproof.comparison.paired import calculate_deltas
from contextproof.config import GateConfig
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.gate.policy import evaluate_policy
from contextproof.gate.verdict import format_verdict_summary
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
    assert "[ADVISORY]" in format_verdict_summary(v)


def test_gate_config_rejects_unknown_family_and_out_of_bounds() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="unknown task_family 'multihop'"):
        GateConfig(per_family_min_accuracy={"multihop": 0.8})

    with pytest.raises(ValidationError, match="unknown task_family 'abstain'"):
        GateConfig(per_family_max_accuracy_drop={"abstain": 0.05})

    with pytest.raises(ValidationError, match="min_format_validity must be in"):
        GateConfig(min_format_validity=1.2)


def test_missing_gated_family_and_unscorable_metric_are_inconclusive() -> None:
    case = _make_case()
    cases_by_id = {case.case_id: case}
    ok_res = grade_results([_make_result("cand-sf", "45")], cases_by_id)
    ok_metrics = aggregate_metrics(ok_res, total_planned=1)

    # Requiring multi_hop floor when multi_hop was never evaluated must NOT silently PASS
    v_missing_fam = evaluate_policy(
        ok_metrics,
        None,
        GateConfig(per_family_min_accuracy={"single_fact": 0.8, "multi_hop": 0.5}),
    )
    assert v_missing_fam.status == VerdictStatus.INCONCLUSIVE
    assert v_missing_fam.exit_code == 2
    assert "MISSING_GATED_FAMILY:multi_hop" in v_missing_fam.reason_codes

    # Empty plan/metrics must return ERROR, never PASS
    empty_metrics = aggregate_metrics([], total_planned=0)
    v_empty = evaluate_policy(empty_metrics, None, GateConfig())
    assert v_empty.status == VerdictStatus.ERROR
    assert v_empty.exit_code == 3

    # Unbounded standalone run returns INCONCLUSIVE when require_baseline_or_floor=True
    v_unbounded = evaluate_policy(ok_metrics, None, GateConfig(require_baseline_or_floor=True))
    assert v_unbounded.status == VerdictStatus.INCONCLUSIVE
    assert "UNBOUNDED_STANDALONE_RUN" in v_unbounded.reason_codes

    # Explicit COVERAGE_ONLY_PASSED when no floor/baseline configured
    v_cov = evaluate_policy(ok_metrics, None, GateConfig())
    assert v_cov.status == VerdictStatus.PASS
    assert v_cov.reason_codes == ["COVERAGE_ONLY_PASSED"]


def test_masked_family_regression_and_abstention_regression_block(tmp_path: Path) -> None:
    sf_case = _make_case()
    sf_case.severity = Severity.MEDIUM
    mh_case = TestCase(
        case_id="MH-001",
        task_family=TaskFamily.MULTI_HOP,
        question="who?",
        answerable=True,
        answer_contract=AnswerContract(type=AnswerContractType.STRING_EXACT, value="Priya Nair"),
        severity=Severity.HIGH,
    )
    abs_case = TestCase(
        case_id="ABS-001",
        task_family=TaskFamily.ABSTENTION,
        question="budget?",
        answerable=False,
        answer_contract=AnswerContract(type=AnswerContractType.STRING_EXACT, value="ABSTAIN"),
        severity=Severity.HIGH,
    )
    cases_by_id = {c.case_id: c for c in (sf_case, mh_case, abs_case)}

    def _vr(run_id: str, cid: str, fam: TaskFamily, sev: Severity, ans: str) -> VariantResult:
        return VariantResult(
            run_id=run_id,
            variant_key=f"{cid}::len=0.50::pos=0.50::fill=neutral",
            case_id=cid,
            task_family=fam,
            severity=sev,
            gold_contract_hash=f"g-{cid}",
            target_tokens=500,
            actual_context_tokens=480,
            local_total_input_tokens=520,
            length_ratio=0.50,
            requested_position=0.50,
            filler_profile=FillerProfile.NEUTRAL,
            raw_answer=ans,
            latency_ms=10.0,
            timestamp="2026-12-15T00:00:01Z",
        )

    base_res = grade_results(
        [
            _vr("base", "SF-001", TaskFamily.SINGLE_FACT, Severity.MEDIUM, "99"),  # base SF fail
            _vr("base", "MH-001", TaskFamily.MULTI_HOP, Severity.HIGH, "Priya Nair"),  # base MH pass
            _vr("base", "ABS-001", TaskFamily.ABSTENTION, Severity.HIGH, "insufficient evidence"),
        ],
        cases_by_id,
    )
    base_metrics = aggregate_metrics(base_res, total_planned=3)
    bpath = save_baseline(tmp_path / "base.json", _make_manifest("base"), base_metrics, base_res)
    base_art = load_baseline(bpath)

    # Candidate flips SF to PASS (+100%) and MH to FAIL (-100%), leaving aggregate accuracy_delta == 0.0!
    # Also drops ABSTENTION to FAIL (excluded from aggregate answer_accuracy).
    cand_res = grade_results(
        [
            _vr("cand", "SF-001", TaskFamily.SINGLE_FACT, Severity.MEDIUM, "45"),
            _vr("cand", "MH-001", TaskFamily.MULTI_HOP, Severity.HIGH, "Pria Nair"),
            _vr("cand", "ABS-001", TaskFamily.ABSTENTION, Severity.HIGH, "$500,000"),
        ],
        cases_by_id,
    )
    cand_metrics = aggregate_metrics(cand_res, total_planned=3)
    comp = calculate_deltas(base_art, _make_manifest("cand"), cand_metrics, cand_res)
    assert comp.compatible is True
    assert comp.accuracy_delta == 0.0
    assert comp.per_family_deltas["single_fact"].accuracy_delta == 1.0
    assert comp.per_family_deltas["multi_hop"].accuracy_delta == -1.0
    assert comp.per_family_deltas["abstention"].accuracy_delta == -1.0

    v = evaluate_policy(cand_metrics, comp, GateConfig(max_unsupported_answer_rate=None), baseline_expected=True)
    assert v.status == VerdictStatus.BLOCK
    assert v.exit_code == 1
    assert "ACCURACY_REGRESSION" not in v.reason_codes
    assert "FAMILY_REGRESSION:multi_hop" in v.reason_codes
    assert "FAMILY_REGRESSION:abstention" in v.reason_codes


def test_format_and_abstention_floors_block() -> None:
    sf_case = _make_case()
    abs_case = TestCase(
        case_id="ABS-001",
        task_family=TaskFamily.ABSTENTION,
        question="budget?",
        answerable=False,
        answer_contract=AnswerContract(type=AnswerContractType.STRING_EXACT, value="ABSTAIN"),
        severity=Severity.CRITICAL,
    )
    cases_by_id = {sf_case.case_id: sf_case, abs_case.case_id: abs_case}
    res = grade_results(
        [
            _make_result("r1", "not-an-integer"),
            VariantResult(
                run_id="r1",
                variant_key="ABS-001::len=0.50::pos=0.50::fill=neutral",
                case_id="ABS-001",
                task_family=TaskFamily.ABSTENTION,
                severity=Severity.CRITICAL,
                gold_contract_hash="g2",
                target_tokens=500,
                actual_context_tokens=480,
                local_total_input_tokens=520,
                length_ratio=0.50,
                requested_position=0.50,
                filler_profile=FillerProfile.NEUTRAL,
                raw_answer="$42k",
                latency_ms=10.0,
                timestamp="2026-12-15T00:00:01Z",
            ),
        ],
        cases_by_id,
    )
    metrics = aggregate_metrics(res, total_planned=2)
    v = evaluate_policy(
        metrics,
        None,
        GateConfig(min_format_validity=0.80, min_abstention_rate=0.90),
    )
    assert v.status == VerdictStatus.BLOCK
    assert "MIN_FORMAT_VALIDITY_VIOLATED" in v.reason_codes
    assert "MIN_ABSTENTION_RATE_VIOLATED" in v.reason_codes
