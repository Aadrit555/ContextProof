"""Release-gate policy and verdict package."""

from contextproof.gate.policy import evaluate_policy
from contextproof.gate.verdict import format_verdict_next_steps, format_verdict_summary

__all__ = ["evaluate_policy", "format_verdict_next_steps", "format_verdict_summary"]
