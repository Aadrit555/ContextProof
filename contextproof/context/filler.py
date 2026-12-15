"""Deterministic neutral and competitive filler generation."""

from __future__ import annotations

import random

from contextproof.models import FillerProfile, TestCase
from contextproof.tokenization.base import BaseTokenizer

_NEUTRAL_PARAGRAPHS = [
    (
        "[FILLER:NEUTRAL] Municipal archive ledger entry 402: The regional water board "
        "completed routine valve inspections across Sector North during the spring maintenance "
        "window. Flow meters recorded steady pressure between 42 and 46 psi, and all "
        "sediment filters were logged as serviceable without replacement."
    ),
    (
        "[FILLER:NEUTRAL] Botanical conservatory bulletin: Seasonal humidity controls in "
        "Glasshouse B were calibrated to 68 percent relative humidity. Fern specimens along "
        "the east walkway received standard misting schedules, while exterior glazing panels "
        "passed annual hail-resistance checks."
    ),
    (
        "[FILLER:NEUTRAL] Maritime harbor log: Tugboat crews completed routine mooring "
        "buoy repainting along Pier 9 before the afternoon tide shift. Visibility remained "
        "above six nautical miles, and channel marker lanterns operated on normal solar "
        "battery reserves."
    ),
    (
        "[FILLER:NEUTRAL] Civic library catalog note: Archival microfiche reels from "
        "1984 through 1989 were transferred to climate-controlled drawers in Vault C. "
        "Index cards were cross-referenced by accession year and shelf bay without "
        "altering the physical reading room hours."
    ),
    (
        "[FILLER:NEUTRAL] Rail depot maintenance summary: Overhead catenary tension "
        "gauges on Track 4 were verified at dawn. Brake-pad inventory bins were restocked "
        "with standard composite shoes, and platform lighting timers were synchronized "
        "to civil twilight tables."
    ),
]

_COMPETITIVE_TEMPLATES = [
    (
        "[FILLER:COMPETITIVE] Draft proposal note (unapproved): An earlier working group "
        "suggested routing {topic} through legacy fallback parameters, though that draft "
        "lacked sign-off and conflicted with the formal specification. Keep in mind that "
        "informal memos do not supersede ratified operational records."
    ),
    (
        "[FILLER:COMPETITIVE] Deprecated checklist excerpt: Previous quarterly audits "
        "referenced provisional targets for {topic} that were later flagged as superseded "
        "during review. Analysts sometimes confuse historical benchmark figures with "
        "current binding requirements."
    ),
    (
        "[FILLER:COMPETITIVE] Adjacent team FAQ: When asked about {topic}, regional "
        "liaisons occasionally cite neighboring-jurisdiction defaults or tentative "
        "estimates. Always verify whether a cited figure belongs to the authoritative "
        "document before relying on it."
    ),
]


def build_filler(
    profile: FillerProfile,
    required_tokens: int,
    case: TestCase,
    seed: int,
    tokenizer: BaseTokenizer,
) -> list[str]:
    """Generate deterministic tagged filler blocks summing to ~required_tokens."""
    if required_tokens <= 0:
        return []

    rng = random.Random(f"{seed}:{case.case_id}:{profile.value}")
    if profile == FillerProfile.NEUTRAL:
        pool = list(_NEUTRAL_PARAGRAPHS)
    else:
        topic = case.tags[0] if case.tags else case.task_family.value
        pool = [tpl.format(topic=topic) for tpl in _COMPETITIVE_TEMPLATES] + list(
            _NEUTRAL_PARAGRAPHS[:2]
        )

    blocks: list[str] = []
    used_tokens = 0
    idx = 0
    while used_tokens < required_tokens:
        template = pool[idx % len(pool)]
        if idx >= len(pool):
            # Vary order deterministically on subsequent cycles
            template = rng.choice(pool)
        block = f"{template} (ref-{idx + 1})"
        btok = tokenizer.count_tokens(block + "\n\n")
        if used_tokens + btok > required_tokens:
            remaining = required_tokens - used_tokens
            if remaining <= 4:
                break
            ids = tokenizer.encode(block)[:remaining]
            trimmed = tokenizer.decode(ids).strip()
            if trimmed:
                blocks.append(trimmed)
                used_tokens += len(ids)
            break
        blocks.append(block)
        used_tokens += btok
        idx += 1

    return blocks
