"""Plan execution loop with bounded retries and attempt persistence."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

from contextproof.context.matrix import build_variant_context
from contextproof.evaluation.metrics import grade_results
from contextproof.execution.retry import retry_allowed
from contextproof.execution.store import RunStore
from contextproof.models import (
    AttemptRecord,
    RunManifest,
    RunPlan,
    SourceDocument,
    TestCase,
    VariantResult,
)
from contextproof.targets.base import BaseTarget, TargetRequest
from contextproof.targets.openai_compatible import TransportError
from contextproof.tokenization.base import BaseTokenizer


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
) -> list[VariantResult]:
    """Execute planned variants (skipping already completed variants when resuming)."""
    do_sleep = sleep_fn if callable(sleep_fn) else time.sleep
    attempt_offsets = initial_attempt_offsets or {}

    results_by_key: dict[str, VariantResult] = {}
    if existing_results:
        for prev in existing_results:
            results_by_key[prev.variant_key] = prev

    is_resume = existing_results is not None
    order_keys = [v.variant_key for v in plan.variants]

    for variant in plan.variants:
        prev = results_by_key.get(variant.variant_key)
        if prev is not None and prev.execution_error is None:
            continue

        built = build_variant_context(
            variant=variant,
            cases_by_id=cases_by_id,
            corpus=corpus,
            tokenizer=tokenizer,
            seed=seed,
            output_reserve_tokens=max_tokens,
            model_context_limit=plan.model_context_limit,
            token_safety_margin=token_safety_margin,
        )
        case = cases_by_id[variant.case_id]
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
        )

        offset = attempt_offsets.get(variant.variant_key, 0)
        attempt_in_invocation = 1
        final_error: str | None = None
        response = None

        while True:
            t0 = time.perf_counter()
            attempt_num = offset + attempt_in_invocation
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
                        error_message=str(exc),
                        retry_reason=reason if allowed else None,
                        elapsed_ms=elapsed_ms,
                        timestamp=datetime.now(UTC).isoformat(),
                    )
                )
                if allowed:
                    attempt_in_invocation += 1
                    do_sleep(delay)
                    continue
                final_error = f"{type(exc).__name__}: {exc}"
                break

        raw_answer = response.answer_text if response is not None else None

        result = VariantResult(
            run_id=manifest.run_id,
            variant_key=variant.variant_key,
            case_id=variant.case_id,
            task_family=variant.task_family,
            severity=case.severity,
            gold_contract_hash=variant.gold_contract_hash,
            target_tokens=variant.target_tokens,
            actual_context_tokens=built.actual_context_tokens,
            local_total_input_tokens=built.total_input_tokens,
            token_safety_margin=built.token_safety_margin,
            safety_margin_tokens=built.safety_margin_tokens,
            effective_input_tokens=built.effective_input_tokens,
            remaining_capacity_tokens=built.remaining_capacity_tokens,
            server_input_tokens=response.server_input_tokens if response else None,
            server_output_tokens=response.server_output_tokens if response else None,
            length_ratio=variant.length_ratio,
            requested_position=variant.position,
            actual_positions=[s.actual_relative_position for s in built.evidence_spans],
            filler_profile=variant.filler_profile,
            is_no_evidence_control=variant.is_no_evidence_control,
            positional_profile_name=variant.positional_profile_name,
            execution_error=final_error,
            raw_answer=raw_answer,
            returned_evidence_ids=response.evidence_ids if response else None,
            retrieved_evidence_ids=response.retrieved_ids if response else None,
            latency_ms=response.latency_ms if response else None,
            timestamp=datetime.now(UTC).isoformat(),
        )
        # Grade against the unredacted answer before persisting any redaction
        grade_results([result], cases_by_id)
        if redact_raw_responses and response is not None:
            result.raw_answer = "[REDACTED]"
            if result.answer_grade is not None and result.answer_grade.normalized_actual is not None:
                result.answer_grade.normalized_actual = "[REDACTED]"

        results_by_key[variant.variant_key] = result
        if is_resume:
            ordered = [results_by_key[k] for k in order_keys if k in results_by_key]
            store.write_results_atomic(manifest.run_id, ordered)
        else:
            store.write_result(result)

    return [results_by_key[k] for k in order_keys if k in results_by_key]
