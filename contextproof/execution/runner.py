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
    allow_post_retry: bool = False,
    has_idempotency_key: bool = False,
    sleep_fn: object | None = None,
) -> list[VariantResult]:
    """Execute all planned variants, persisting every attempt and raw result."""
    do_sleep = sleep_fn if callable(sleep_fn) else time.sleep
    results: list[VariantResult] = []

    for variant in plan.variants:
        built = build_variant_context(
            variant=variant,
            cases_by_id=cases_by_id,
            corpus=corpus,
            tokenizer=tokenizer,
            seed=seed,
            output_reserve_tokens=max_tokens,
            model_context_limit=plan.model_context_limit,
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

        attempt_num = 1
        final_error: str | None = None
        response = None

        while True:
            t0 = time.perf_counter()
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
                    attempt_num,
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
                    attempt_num += 1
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
        store.write_result(result)
        results.append(result)

    return results
