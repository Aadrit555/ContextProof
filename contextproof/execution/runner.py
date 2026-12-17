"""Plan execution loop with bounded retries, concurrency, cancellation, and attempt persistence."""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime

from contextproof.context.builder import DEFAULT_SYSTEM_TEMPLATE
from contextproof.context.matrix import build_variant_context
from contextproof.evaluation.agent import grade_agent_trace
from contextproof.evaluation.metrics import grade_results
from contextproof.execution.isolation import StagedWorkspace, stage_agent_workspace
from contextproof.execution.retry import retry_allowed
from contextproof.execution.store import RunStore
from contextproof.models import (
    AgentTraceSummary,
    AttemptRecord,
    ExecutionMode,
    PlannedVariant,
    RunManifest,
    RunPlan,
    SourceDocument,
    TestCase,
    VariantResult,
)
from contextproof.security import SecretRegistry
from contextproof.targets.base import BaseTarget, TargetRequest
from contextproof.targets.openai_compatible import TransportError
from contextproof.tokenization.base import BaseTokenizer


def _run_single_variant(
    variant: PlannedVariant,
    *,
    manifest: RunManifest,
    cases_by_id: dict[str, TestCase],
    corpus: dict[str, SourceDocument],
    tokenizer: BaseTokenizer,
    target: BaseTarget,
    store: RunStore,
    plan_context_limit: int,
    seed: int,
    max_tokens: int,
    temperature: float,
    top_p: float,
    redact_raw_responses: bool,
    token_safety_margin: float,
    max_retries: int,
    allow_post_retry: bool,
    has_idempotency_key: bool,
    attempt_offset: int,
    do_sleep: Callable[[float], None],
    cancel_event: threading.Event | None,
    secret_registry: SecretRegistry | None,
    allow_unsafe_agent: bool = False,
) -> VariantResult:
    case = cases_by_id[variant.case_id]
    staged_ws: StagedWorkspace | None = None
    workspace_errors: list[str] = []
    if variant.execution_mode == ExecutionMode.AGENT_EVAL or case.agent_spec is not None:
        if case.agent_spec is not None:
            staged_ws = stage_agent_workspace(
                manifest.isolation_tier or case.agent_spec.isolation_tier,
                case.agent_spec,
                allow_unsafe_agent=allow_unsafe_agent,
            )
        sys_prompt = case.system_template or DEFAULT_SYSTEM_TEMPLATE
        user_prompt = case.question
        req = TargetRequest(
            variant_key=variant.variant_key,
            case_id=variant.case_id,
            question=case.question,
            system_prompt=sys_prompt,
            user_prompt=user_prompt,
            rendered_context="",
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            trial_index=variant.trial_index,
            run_id=manifest.run_id,
            agent_spec=case.agent_spec,
        )
        raw_tok = tokenizer.count_tokens(sys_prompt) + tokenizer.count_tokens(user_prompt)
        actual_ctx_tok = 0
        safety_margin_tok = 0
        eff_tok = raw_tok
        rem_cap = plan_context_limit - max_tokens - eff_tok
        actual_positions: list[float] = []
    else:
        built = build_variant_context(
            variant=variant,
            cases_by_id=cases_by_id,
            corpus=corpus,
            tokenizer=tokenizer,
            seed=seed,
            output_reserve_tokens=max_tokens,
            model_context_limit=plan_context_limit,
            token_safety_margin=token_safety_margin,
        )
        req = TargetRequest(
            variant_key=variant.variant_key,
            case_id=variant.case_id,
            question=case.question,
            system_prompt=built.system_prompt,
            user_prompt=built.user_prompt,
            rendered_context=built.rendered_context,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            trial_index=variant.trial_index,
            run_id=manifest.run_id,
            agent_spec=None,
        )
        actual_ctx_tok = built.actual_context_tokens
        raw_tok = built.total_input_tokens
        safety_margin_tok = built.safety_margin_tokens
        eff_tok = built.effective_input_tokens
        rem_cap = built.remaining_capacity_tokens
        actual_positions = [s.actual_relative_position for s in built.evidence_spans]

    attempt_in_invocation = 1
    final_error: str | None = None
    response = None

    while True:
        if cancel_event is not None and cancel_event.is_set():
            final_error = "RunCancelledError: execution stopped by cancellation request"
            break
        t0 = time.perf_counter()
        attempt_num = attempt_offset + attempt_in_invocation
        try:
            response = target.complete(req)
            elapsed_ms = response.latency_ms or round((time.perf_counter() - t0) * 1000.0, 2)
            store.write_attempt(
                AttemptRecord(
                    attempt_id=uuid.uuid4().hex[:12],
                    run_id=manifest.run_id,
                    variant_key=variant.variant_key,
                    attempt_number=attempt_num,
                    target_kind=target.target_kind,
                    endpoint_identity=target.endpoint_identity(),
                    status_code=response.status_code,
                    success=True,
                    elapsed_ms=elapsed_ms,
                    timestamp=datetime.now(UTC).isoformat(),
                )
            )
            break
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            status_code = exc.status_code if isinstance(exc, TransportError) else None
            allowed, reason, delay = retry_allowed(
                target.target_kind,
                exc,
                attempt_in_invocation,
                max_retries=max_retries,
                allow_post_retry=allow_post_retry,
                has_idempotency_key=has_idempotency_key,
            )
            if cancel_event is not None and cancel_event.is_set():
                allowed = False
            raw_err = f"{type(exc).__name__}: {exc}"
            clean_err = (
                secret_registry.scrub_text(raw_err)
                if secret_registry is not None
                else raw_err
            )
            store.write_attempt(
                AttemptRecord(
                    attempt_id=uuid.uuid4().hex[:12],
                    run_id=manifest.run_id,
                    variant_key=variant.variant_key,
                    attempt_number=attempt_num,
                    target_kind=target.target_kind,
                    endpoint_identity=target.endpoint_identity(),
                    status_code=status_code,
                    success=False,
                    error_type=type(exc).__name__,
                    error_message=clean_err,
                    retry_reason=reason if allowed else None,
                    elapsed_ms=elapsed_ms,
                    timestamp=datetime.now(UTC).isoformat(),
                )
            )
            if allowed:
                attempt_in_invocation += 1
                do_sleep(delay)
                continue
            final_error = clean_err
            break

    raw_answer = response.answer_text if response is not None else None
    if staged_ws is not None:
        try:
            if response is not None and case.agent_spec and case.agent_spec.expected_files:
                workspace_errors = staged_ws.verify_expected_files(case.agent_spec.expected_files)
        finally:
            staged_ws.cleanup()
    trace = (
        response.agent_trace
        if (response is not None and isinstance(response.agent_trace, AgentTraceSummary))
        else None
    )
    tool_ok, tool_reasons = grade_agent_trace(trace, case.agent_spec)
    if workspace_errors:
        tool_ok = False
        tool_reasons.extend(workspace_errors)

    result = VariantResult(
        run_id=manifest.run_id,
        variant_key=variant.variant_key,
        case_id=variant.case_id,
        task_family=variant.task_family,
        severity=case.severity,
        gold_contract_hash=variant.gold_contract_hash,
        target_tokens=variant.target_tokens,
        actual_context_tokens=actual_ctx_tok,
        local_total_input_tokens=raw_tok,
        token_safety_margin=token_safety_margin if variant.execution_mode != ExecutionMode.AGENT_EVAL else 0.0,
        safety_margin_tokens=safety_margin_tok,
        effective_input_tokens=eff_tok,
        remaining_capacity_tokens=rem_cap,
        server_input_tokens=response.server_input_tokens if response else None,
        server_output_tokens=response.server_output_tokens if response else None,
        length_ratio=variant.length_ratio,
        requested_position=variant.position,
        actual_positions=actual_positions,
        filler_profile=variant.filler_profile,
        is_no_evidence_control=variant.is_no_evidence_control,
        positional_profile_name=variant.positional_profile_name,
        trial_index=variant.trial_index,
        execution_mode=variant.execution_mode,
        served_provider=response.served_provider if response else None,
        served_model=response.served_model if response else None,
        route_source=response.route_source if response else None,
        agent_trace=trace,
        tool_policy_passed=tool_ok,
        tool_policy_reasons=tool_reasons,
        execution_error=final_error,
        raw_answer=raw_answer,
        returned_evidence_ids=response.evidence_ids if response else None,
        retrieved_evidence_ids=response.retrieved_ids if response else None,
        latency_ms=response.latency_ms if response else None,
        timestamp=datetime.now(UTC).isoformat(),
    )
    # Grade against the unredacted answer before persisting any redaction
    grade_results([result], cases_by_id)
    if result.tool_policy_passed is False and result.answer_grade is not None:
        result.answer_grade.passed = False
        result.answer_grade.score = 0.0
        result.answer_grade.reason = f"tool_policy_failed:{','.join(result.tool_policy_reasons)}"
    if redact_raw_responses and response is not None:
        result.raw_answer = "[REDACTED]"
        if result.answer_grade is not None and result.answer_grade.normalized_actual is not None:
            result.answer_grade.normalized_actual = "[REDACTED]"
    return result


def execute_plan(
    plan: RunPlan,
    manifest: RunManifest,
    cases_by_id: dict[str, TestCase],
    corpus: dict[str, SourceDocument],
    tokenizer: BaseTokenizer,
    target: BaseTarget,
    store: RunStore,
    *,
    seed: int,
    max_tokens: int,
    temperature: float,
    top_p: float,
    redact_raw_responses: bool = False,
    token_safety_margin: float = 0.0,
    max_retries: int = 2,
    allow_post_retry: bool = False,
    has_idempotency_key: bool = False,
    sleep_fn: object | None = None,
    existing_results: list[VariantResult] | None = None,
    initial_attempt_offsets: dict[str, int] | None = None,
    concurrency: int = 1,
    cancel_event: threading.Event | None = None,
    secret_registry: SecretRegistry | None = None,
    on_progress: Callable[[VariantResult], None] | None = None,
    allow_unsafe_agent: bool = False,
) -> list[VariantResult]:
    """Execute planned variants (supporting concurrency, cancellation, and --resume-failed)."""
    do_sleep = sleep_fn if callable(sleep_fn) else time.sleep
    attempt_offsets = initial_attempt_offsets or {}

    results_by_key: dict[str, VariantResult] = {}
    if existing_results:
        for prev in existing_results:
            results_by_key[prev.variant_key] = prev

    is_resume = existing_results is not None
    order_keys = [v.variant_key for v in plan.variants]
    pending: list[PlannedVariant] = []
    for variant in plan.variants:
        prev = results_by_key.get(variant.variant_key)
        if prev is not None and prev.execution_error is None:
            continue
        pending.append(variant)

    def _record_result(res: VariantResult) -> None:
        results_by_key[res.variant_key] = res
        if res.served_model and not manifest.served_model:
            manifest.served_model = res.served_model
        if res.served_provider and not manifest.served_provider:
            manifest.served_provider = res.served_provider
        if res.route_source and not manifest.route_source:
            manifest.route_source = res.route_source
        if is_resume:
            ordered = [results_by_key[k] for k in order_keys if k in results_by_key]
            store.write_results_atomic(manifest.run_id, ordered)
        else:
            store.write_result(res)
        if on_progress is not None:
            on_progress(res)

    common_kwargs = {
        "manifest": manifest,
        "cases_by_id": cases_by_id,
        "corpus": corpus,
        "tokenizer": tokenizer,
        "target": target,
        "store": store,
        "plan_context_limit": plan.model_context_limit,
        "seed": seed,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "top_p": top_p,
        "redact_raw_responses": redact_raw_responses,
        "token_safety_margin": token_safety_margin,
        "max_retries": max_retries,
        "allow_post_retry": allow_post_retry,
        "has_idempotency_key": has_idempotency_key,
        "do_sleep": do_sleep,
        "cancel_event": cancel_event,
        "secret_registry": secret_registry,
        "allow_unsafe_agent": allow_unsafe_agent,
    }

    if concurrency <= 1 or len(pending) <= 1:
        for variant in pending:
            if cancel_event is not None and cancel_event.is_set():
                break
            res = _run_single_variant(
                variant,
                attempt_offset=attempt_offsets.get(variant.variant_key, 0),
                **common_kwargs,
            )
            _record_result(res)
    else:
        max_workers = max(1, min(concurrency, len(pending)))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = {
                pool.submit(
                    _run_single_variant,
                    variant,
                    attempt_offset=attempt_offsets.get(variant.variant_key, 0),
                    **common_kwargs,
                ): variant
                for variant in pending
            }
            for fut in as_completed(futs):
                res = fut.result()
                _record_result(res)

    return [results_by_key[k] for k in order_keys if k in results_by_key]
