"""Positional profile loading and pair validation for RoPE vs. YaRN comparisons."""

from __future__ import annotations

from contextproof.config import ContextProofConfig, PositionalProfileConfig
from contextproof.errors import ConfigError


def load_positional_profiles(
    config: ContextProofConfig,
    profile_a: str | None = None,
    profile_b: str | None = None,
) -> tuple[PositionalProfileConfig, PositionalProfileConfig]:
    """Load a pair of positional profiles (defaulting to the first two configured)."""
    profiles = config.positional_profiles
    if len(profiles) < 2:
        raise ConfigError(
            "At least two positional_profiles (e.g. native and yarn) must be configured"
        )
    names = list(profiles.keys())
    name_a = profile_a or names[0]
    name_b = profile_b or names[1]
    if name_a not in profiles:
        raise ConfigError(f"Unknown positional profile: {name_a}")
    if name_b not in profiles:
        raise ConfigError(f"Unknown positional profile: {name_b}")
    if name_a == name_b:
        raise ConfigError("Positional comparison requires two distinct profiles")
    return profiles[name_a], profiles[name_b]


def validate_profile_pair(
    a: PositionalProfileConfig,
    b: PositionalProfileConfig,
) -> list[str]:
    """Validate a positional profile pair and return honest provenance warnings."""
    warnings: list[str] = []
    if a.model != b.model or a.model_revision != b.model_revision:
        warnings.append(
            f"Checkpoint mismatch ({a.model} vs {b.model}): "
            "treat as a deployment comparison, not a causal RoPE-vs-YaRN test."
        )
    if (a.tokenizer or "") != (b.tokenizer or ""):
        warnings.append(
            "Tokenizer mismatch between positional profiles; token-position alignment may differ."
        )
    if a.provenance.value == "declared" or b.provenance.value == "declared":
        warnings.append(
            "One or both positional configs are user-declared only and not runtime-verified."
        )
    return warnings
