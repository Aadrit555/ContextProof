"""Token-aware context builder with budget preflight."""

from __future__ import annotations

import math

from contextproof.context.filler import build_filler
from contextproof.context.placement import place_evidence
from contextproof.errors import ContextBuildError
from contextproof.models import (
    BuiltContext,
    FillerProfile,
    SourceDocument,
    TestCase,
)
from contextproof.tokenization.base import BaseTokenizer

DEFAULT_SYSTEM_TEMPLATE = (
    "You are a precise document-grounded assistant. Answer ONLY using the provided "
    "context documents. If the context does not contain enough evidence to answer, "
    "state 'insufficient evidence'. When citing sources, include their exact source IDs."
)

DEFAULT_QUERY_TEMPLATE = (
    "Context:\n{context}\n\nQuestion: {question}\n"
    "Provide a concise answer and list supporting source IDs if available."
)


def build_context(
    case: TestCase,
    corpus: dict[str, SourceDocument],
    target_tokens: int,
    position: float,
    filler_profile: FillerProfile,
    tokenizer: BaseTokenizer,
    *,
    seed: int = 20261215,
    output_reserve_tokens: int = 256,
    model_context_limit: int = 16384,
    token_safety_margin: float = 0.0,
    is_no_evidence_control: bool = False,
) -> BuiltContext:
    """Build a token-counted prompt variant with controlled evidence position and filler."""
    if not (0.0 <= token_safety_margin <= 0.5):
        raise ContextBuildError(
            f"token_safety_margin must be in [0.0, 0.5], got {token_safety_margin}"
        )

    system_prompt = case.system_template or DEFAULT_SYSTEM_TEMPLATE
    query_tpl = case.query_template or DEFAULT_QUERY_TEMPLATE

    # Overhead tokens for system prompt and query wrapper
    empty_user = query_tpl.format(context="", question=case.question)
    overhead_tokens = tokenizer.count_tokens(system_prompt) + tokenizer.count_tokens(empty_user)

    if overhead_tokens + output_reserve_tokens >= model_context_limit:
        raise ContextBuildError(
            f"Prompt overhead ({overhead_tokens}) + output reserve ({output_reserve_tokens}) "
            f"exceeds model_context_limit ({model_context_limit})"
        )

    max_context_tokens = model_context_limit - overhead_tokens - output_reserve_tokens
    if target_tokens > max_context_tokens:
        raise ContextBuildError(
            f"{case.case_id}: target_tokens ({target_tokens}) exceeds available context "
            f"budget ({max_context_tokens} tokens after overhead={overhead_tokens} and "
            f"output_reserve={output_reserve_tokens})"
        )

    evidence_segments: list[tuple[str, str, str]] = []
    if not is_no_evidence_control:
        for sid in case.source_ids:
            doc = corpus[sid]
            header = f"[SOURCE:{doc.source_id}]"
            if doc.effective_date:
                header += f" (effective_date={doc.effective_date})"
            if doc.revision:
                header += f" (revision={doc.revision})"
            block_text = f"{header}\n{doc.content}"
            evidence_segments.append((doc.source_id, doc.source_id, block_text))

    evidence_tokens = sum(
        tokenizer.count_tokens(text + "\n\n") for _, _, text in evidence_segments
    )
    if evidence_tokens > max_context_tokens:
        raise ContextBuildError(
            f"{case.case_id}: source documents ({evidence_tokens} tokens) exceed "
            f"available context budget ({max_context_tokens} tokens)"
        )

    needed_filler_tokens = max(0, target_tokens - evidence_tokens)
    filler_blocks = build_filler(
        profile=filler_profile,
        required_tokens=needed_filler_tokens,
        case=case,
        seed=seed,
        tokenizer=tokenizer,
    )

    rendered_context, spans = place_evidence(
        evidence_segments=evidence_segments,
        filler_blocks=filler_blocks,
        target_position=position,
        tokenizer=tokenizer,
    )

    user_prompt = query_tpl.format(context=rendered_context, question=case.question)
    actual_context_tokens = tokenizer.count_tokens(rendered_context)
    total_input_tokens = tokenizer.count_tokens(system_prompt) + tokenizer.count_tokens(user_prompt)
    safety_margin_tokens = math.ceil(total_input_tokens * token_safety_margin)
    effective_input_tokens = total_input_tokens + safety_margin_tokens
    remaining_capacity_tokens = model_context_limit - output_reserve_tokens - effective_input_tokens

    if effective_input_tokens + output_reserve_tokens > model_context_limit:
        raise ContextBuildError(
            f"{case.case_id}: effective_input_tokens ({effective_input_tokens} = "
            f"raw {total_input_tokens} + margin {safety_margin_tokens}) + "
            f"output_reserve ({output_reserve_tokens}) > model_context_limit ({model_context_limit})"
        )

    return BuiltContext(
        rendered_context=rendered_context,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        target_tokens=target_tokens,
        actual_context_tokens=actual_context_tokens,
        total_input_tokens=total_input_tokens,
        token_safety_margin=token_safety_margin,
        safety_margin_tokens=safety_margin_tokens,
        effective_input_tokens=effective_input_tokens,
        remaining_capacity_tokens=remaining_capacity_tokens,
        output_reserve_tokens=output_reserve_tokens,
        evidence_spans=spans,
        requested_position=position,
        filler_profile=filler_profile,
        filler_tokens=max(0, actual_context_tokens - evidence_tokens),
        truncated=False,
        is_no_evidence_control=is_no_evidence_control,
        tokenizer=tokenizer.tokenizer_identity(),
    )
