"""Deterministic evidence placement and token-offset measurement."""

from __future__ import annotations

from contextproof.errors import ContextBuildError
from contextproof.models import EvidenceSpan
from contextproof.tokenization.base import BaseTokenizer


def place_evidence(
    evidence_segments: list[tuple[str, str, str]],
    filler_blocks: list[str],
    target_position: float,
    tokenizer: BaseTokenizer,
) -> tuple[str, list[EvidenceSpan]]:
    """Place evidence segments near target_position (0..1) among filler blocks.

    Each item in evidence_segments is (evidence_id, source_id, text).
    """
    if not (0.0 <= target_position <= 1.0):
        raise ContextBuildError(f"target_position must be in [0, 1], got {target_position}")

    if not evidence_segments:
        rendered = "\n\n".join(filler_blocks)
        return rendered, []

    if not filler_blocks:
        rendered = "\n\n".join(text for _, _, text in evidence_segments)
        spans = measure_evidence_position(rendered, evidence_segments, tokenizer)
        return rendered, spans

    filler_tokens = [tokenizer.count_tokens(b + "\n\n") for b in filler_blocks]
    total_filler_tokens = sum(filler_tokens)
    target_filler_prefix = total_filler_tokens * target_position

    # Find split index in filler_blocks closest to target_filler_prefix
    best_idx = 0
    best_diff = abs(0.0 - target_filler_prefix)
    cum = 0
    for i, tlen in enumerate(filler_tokens, start=1):
        cum += tlen
        diff = abs(cum - target_filler_prefix)
        if diff < best_diff:
            best_diff = diff
            best_idx = i

    ordered_blocks = (
        filler_blocks[:best_idx]
        + [text for _, _, text in evidence_segments]
        + filler_blocks[best_idx:]
    )
    rendered = "\n\n".join(ordered_blocks)
    spans = measure_evidence_position(rendered, evidence_segments, tokenizer)
    return rendered, spans


def measure_evidence_position(
    rendered: str,
    evidence_segments: list[tuple[str, str, str]],
    tokenizer: BaseTokenizer,
) -> list[EvidenceSpan]:
    """Compute exact local token start/end and relative position for each evidence segment."""
    total_tokens = max(1, tokenizer.count_tokens(rendered))
    spans: list[EvidenceSpan] = []
    search_from = 0
    for eid, sid, text in evidence_segments:
        char_idx = rendered.find(text, search_from)
        if char_idx == -1:
            char_idx = rendered.find(text)
        if char_idx == -1:
            raise ContextBuildError(
                f"Evidence '{eid}' from '{sid}' missing from rendered context"
            )
        prefix_tokens = tokenizer.count_tokens(rendered[:char_idx])
        seg_tokens = tokenizer.count_tokens(text)
        start_tok = prefix_tokens
        end_tok = prefix_tokens + seg_tokens
        mid_tok = (start_tok + end_tok) / 2.0
        rel_pos = min(1.0, max(0.0, mid_tok / total_tokens))
        spans.append(
            EvidenceSpan(
                evidence_id=eid,
                source_id=sid,
                start_token=start_tok,
                end_token=end_tok,
                actual_relative_position=round(rel_pos, 4),
            )
        )
        search_from = char_idx + len(text)
    return spans
