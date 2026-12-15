"""Baseline and paired comparison package."""

from contextproof.comparison.baseline import (
    BaselineArtifact,
    check_compatibility,
    load_baseline,
    save_baseline,
)
from contextproof.comparison.paired import calculate_deltas, pair_results

__all__ = [
    "BaselineArtifact",
    "calculate_deltas",
    "check_compatibility",
    "load_baseline",
    "pair_results",
    "save_baseline",
]
