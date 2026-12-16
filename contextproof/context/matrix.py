"""Matrix helper for building contexts across a RunPlan."""

from __future__ import annotations

from contextproof.context.builder import build_context
from contextproof.models import BuiltContext, PlannedVariant, SourceDocument, TestCase
from contextproof.tokenization.base import BaseTokenizer


def build_variant_context(
    variant: PlannedVariant,
    cases_by_id: dict[str, TestCase],
    corpus: dict[str, SourceDocument],
    tokenizer: BaseTokenizer,
    *,
    seed: int,
    output_reserve_tokens: int,
    model_context_limit: int,
    token_safety_margin: float = 0.0,
) -> BuiltContext:
    """Build the BuiltContext for a single PlannedVariant."""
    case = cases_by_id[variant.case_id]
    return build_context(
        case=case,
        corpus=corpus,
        target_tokens=variant.target_tokens,
        position=variant.position,
        filler_profile=variant.filler_profile,
        tokenizer=tokenizer,
        seed=seed,
        output_reserve_tokens=output_reserve_tokens,
        model_context_limit=model_context_limit,
        token_safety_margin=token_safety_margin,
        is_no_evidence_control=variant.is_no_evidence_control,
    )
