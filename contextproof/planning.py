"""Deterministic run-plan and token/request/cost budget estimation."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime

from contextproof.config import ContextProofConfig, hash_config
from contextproof.context.builder import DEFAULT_QUERY_TEMPLATE, DEFAULT_SYSTEM_TEMPLATE
from contextproof.corpus import hash_sources
from contextproof.errors import ConfigError
from contextproof.models import (
    ExecutionMode,
    FillerProfile,
    PlannedVariant,
    RunPlan,
    SourceDocument,
    TestCase,
    TokenizerIdentity,
)
from contextproof.suite import hash_gold_contract, hash_suite
from contextproof.tokenization.base import BaseTokenizer

PROFILE_DEFAULTS: dict[str, dict[str, object]] = {
    "pr-smoke": {
        "max_cases": 6,
        "lengths": [0.50, 0.85],
        "positions": [0.10, 0.50, 0.90],
        "fillers": [FillerProfile.NEUTRAL],
    },
    "extended": {
        "max_cases": None,
        "lengths": [0.25, 0.50, 0.85],
        "positions": [0.10, 0.50, 0.90],
        "fillers": [FillerProfile.NEUTRAL, FillerProfile.COMPETITIVE],
    },
    "rope-yarn": {
        "max_cases": 6,
        "lengths": [0.25, 0.75, 0.95],
        "positions": [0.10, 0.50, 0.90],
        "fillers": [FillerProfile.NEUTRAL],
    },
}


def _select_cases(cases: list[TestCase], max_cases: int | None) -> list[TestCase]:
    if max_cases is None or max_cases >= len(cases):
        return list(cases)
    # Prioritize critical/high cases while preserving deterministic suite order
    priority = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    ranked = sorted(
        enumerate(cases),
        key=lambda item: (priority.get(item[1].severity.value, 9), item[0]),
    )
    chosen_indices = sorted(idx for idx, _ in ranked[:max_cases])
    return [cases[idx] for idx in chosen_indices]


def resolve_execution_mode(config: ContextProofConfig) -> ExecutionMode:
    """Resolve the explicit evaluation execution mode from config."""
    if config.hermes.enabled:
        return ExecutionMode.AGENT_EVAL
    if config.application.enabled and not config.application.accepts_injected_context:
        return ExecutionMode.APPLICATION_EVAL
    return ExecutionMode.CONTEXT_STRESS


def build_run_plan(
    config: ContextProofConfig,
    cases: list[TestCase],
    corpus: dict[str, SourceDocument],
    tokenizer_identity: TokenizerIdentity,
    *,
    profile_override: str | None = None,
    positional_profile_names: list[str] | None = None,
    tokenizer: BaseTokenizer | None = None,
) -> RunPlan:
    """Build a deterministic RunPlan without making any network/model calls."""
    profile_name = profile_override or config.experiment.profile
    defaults = PROFILE_DEFAULTS.get(profile_name)
    if defaults is None and profile_name != config.experiment.profile:
        raise ConfigError(f"Unknown profile: {profile_name}")

    exec_mode = resolve_execution_mode(config)
    trials = config.experiment.trials_per_variant

    if profile_override and defaults:
        max_cases = defaults["max_cases"]  # type: ignore[assignment]
        lengths = list(defaults["lengths"])  # type: ignore[arg-type]
        positions = list(defaults["positions"])  # type: ignore[arg-type]
        fillers = list(defaults["fillers"])  # type: ignore[arg-type]
    else:
        max_cases = config.experiment.max_cases
        if max_cases is None and defaults:
            max_cases = defaults["max_cases"]  # type: ignore[assignment]
        lengths = list(config.experiment.lengths)
        positions = list(config.experiment.positions)
        fillers = list(config.experiment.fillers)

    selected_cases = _select_cases(cases, max_cases)
    context_limit = config.model.context_limit
    if positional_profile_names:
        limits = [
            config.positional_profiles[name].context_limit
            for name in positional_profile_names
            if name in config.positional_profiles
        ]
        if limits:
            context_limit = min(limits)

    profiles_to_run: list[str | None] = (
        list(positional_profile_names) if positional_profile_names else [None]
    )

    output_reserve = config.model.generation.max_tokens
    safety_margin = config.model.token_safety_margin

    overhead_by_case: dict[str, int] = {}
    if tokenizer is not None:
        for case in selected_cases:
            sys_p = case.system_template or DEFAULT_SYSTEM_TEMPLATE
            qry_p = (case.query_template or DEFAULT_QUERY_TEMPLATE).format(
                context="", question=case.question
            )
            overhead_by_case[case.case_id] = (
                tokenizer.count_tokens(sys_p) + tokenizer.count_tokens(qry_p)
            )

    def _variant_budget(case_id: str, target_tok: int) -> tuple[int, int, int, int]:
        raw_prompt = target_tok + overhead_by_case.get(case_id, 0)
        margin_tok = math.ceil(raw_prompt * safety_margin)
        eff_prompt = raw_prompt + margin_tok
        remaining = context_limit - output_reserve - eff_prompt
        return raw_prompt, margin_tok, eff_prompt, remaining

    variants: list[PlannedVariant] = []
    for p_name in profiles_to_run:
        for case in selected_cases:
            gold_hash = hash_gold_contract(case)
            if exec_mode == ExecutionMode.AGENT_EVAL or case.agent_spec is not None:
                raw_p = overhead_by_case.get(case.case_id, 0)
                marg_t = math.ceil(raw_p * safety_margin)
                eff_p = raw_p + marg_t
                rem_c = context_limit - output_reserve - eff_p
                for t_idx in range(1, trials + 1):
                    vkey = f"{case.case_id}::agent"
                    if p_name:
                        vkey = f"{p_name}::{vkey}"
                    if trials > 1:
                        vkey = f"{vkey}::trial={t_idx}"
                    variants.append(
                        PlannedVariant(
                            variant_key=vkey,
                            case_id=case.case_id,
                            task_family=case.task_family,
                            gold_contract_hash=gold_hash,
                            target_tokens=0,
                            estimated_prompt_tokens=raw_p,
                            safety_margin_tokens=marg_t,
                            effective_input_tokens=eff_p,
                            remaining_capacity_tokens=rem_c,
                            length_ratio=0.0,
                            position=0.0,
                            filler_profile=FillerProfile.NEUTRAL,
                            is_no_evidence_control=False,
                            positional_profile_name=p_name,
                            trial_index=t_idx,
                            execution_mode=ExecutionMode.AGENT_EVAL,
                        )
                    )
                continue

            for length_ratio in lengths:
                target_tokens = max(
                    256,
                    int((context_limit - output_reserve) * length_ratio),
                )
                raw_p, marg_t, eff_p, rem_c = _variant_budget(case.case_id, target_tokens)
                for position in positions:
                    for filler in fillers:
                        base_vkey = (
                            f"{case.case_id}::len={length_ratio:.2f}"
                            f"::pos={position:.2f}::fill={filler.value}"
                        )
                        if p_name:
                            base_vkey = f"{p_name}::{base_vkey}"
                        for t_idx in range(1, trials + 1):
                            vkey = f"{base_vkey}::trial={t_idx}" if trials > 1 else base_vkey
                            variants.append(
                                PlannedVariant(
                                    variant_key=vkey,
                                    case_id=case.case_id,
                                    task_family=case.task_family,
                                    gold_contract_hash=gold_hash,
                                    target_tokens=target_tokens,
                                    estimated_prompt_tokens=raw_p,
                                    safety_margin_tokens=marg_t,
                                    effective_input_tokens=eff_p,
                                    remaining_capacity_tokens=rem_c,
                                    length_ratio=length_ratio,
                                    position=position,
                                    filler_profile=filler,
                                    is_no_evidence_control=False,
                                    positional_profile_name=p_name,
                                    trial_index=t_idx,
                                    execution_mode=exec_mode,
                                )
                            )
            if case.include_no_evidence_control:
                ctrl_tokens = max(256, int((context_limit - output_reserve) * lengths[0]))
                raw_p, marg_t, eff_p, rem_c = _variant_budget(case.case_id, ctrl_tokens)
                vkey = f"{case.case_id}::no_evidence_control"
                if p_name:
                    vkey = f"{p_name}::{vkey}"
                variants.append(
                    PlannedVariant(
                        variant_key=vkey,
                        case_id=case.case_id,
                        task_family=case.task_family,
                        gold_contract_hash=gold_hash,
                        target_tokens=ctrl_tokens,
                        estimated_prompt_tokens=raw_p,
                        safety_margin_tokens=marg_t,
                        effective_input_tokens=eff_p,
                        remaining_capacity_tokens=rem_c,
                        length_ratio=lengths[0],
                        position=0.50,
                        filler_profile=FillerProfile.NEUTRAL,
                        is_no_evidence_control=True,
                        positional_profile_name=p_name,
                        trial_index=1,
                        execution_mode=exec_mode,
                    )
                )

    est_in = sum(v.estimated_prompt_tokens for v in variants)
    total_margin = sum(v.safety_margin_tokens for v in variants)
    eff_in = sum(v.effective_input_tokens for v in variants)
    max_raw = max((v.estimated_prompt_tokens for v in variants), default=0)
    max_margin = max((v.safety_margin_tokens for v in variants), default=0)
    max_eff = max((v.effective_input_tokens for v in variants), default=0)
    min_rem = min(
        (v.remaining_capacity_tokens for v in variants),
        default=context_limit - output_reserve,
    )

    preflight_warnings: list[str] = []
    worst_total = max_eff + output_reserve
    if min_rem < 0:
        preflight_warnings.append(
            f"Budget exceeded: worst-case effective input ({max_eff} = raw {max_raw} + "
            f"margin {max_margin}) + output reserve ({output_reserve}) = {worst_total} tokens "
            f"> context_limit ({context_limit}) by {-min_rem} tokens."
        )
    elif context_limit > 0 and (worst_total / context_limit) >= config.model.preflight_warn_utilization:
        preflight_warnings.append(
            f"Near context limit: worst-case effective input + output ({worst_total} tokens) "
            f"uses {worst_total / context_limit:.1%} of context_limit ({context_limit}); "
            f"remaining capacity is {min_rem} tokens."
        )

    est_out = len(variants) * output_reserve
    est_cost: float | None = None
    if config.pricing is not None:
        est_cost = (
            (est_in / 1_000_000.0) * config.pricing.input_per_1m_usd
            + (est_out / 1_000_000.0) * config.pricing.output_per_1m_usd
        )

    cfg_hash = hash_config(config)
    s_hash = hash_suite(cases)
    c_hash = hash_sources(corpus)
    plan_seed = json.dumps(
        {
            "profile": profile_name,
            "cfg": cfg_hash,
            "suite": s_hash,
            "corpus": c_hash,
            "variants": [v.variant_key for v in variants],
        },
        sort_keys=True,
    )
    plan_id = hashlib.sha256(plan_seed.encode("utf-8")).hexdigest()[:16]

    return RunPlan(
        plan_id=plan_id,
        profile_name=profile_name,
        created_at=datetime.now(UTC).isoformat(),
        config_hash=cfg_hash,
        suite_hash=s_hash,
        corpus_hash=c_hash,
        tokenizer=tokenizer_identity,
        model_context_limit=context_limit,
        output_reserve_tokens=output_reserve,
        token_safety_margin=safety_margin,
        variants=variants,
        total_requests=len(variants),
        estimated_input_tokens=est_in,
        safety_margin_tokens=total_margin,
        effective_estimated_input_tokens=eff_in,
        max_variant_raw_input_tokens=max_raw,
        max_variant_margin_tokens=max_margin,
        max_variant_effective_input_tokens=max_eff,
        min_remaining_capacity_tokens=min_rem,
        preflight_warnings=preflight_warnings,
        estimated_output_tokens=est_out,
        estimated_cost_usd=est_cost,
    )


def estimate_request_count(plan: RunPlan) -> int:
    return plan.total_requests


def estimate_token_budget(plan: RunPlan) -> tuple[int, int]:
    return plan.estimated_input_tokens, plan.estimated_output_tokens
