"""Domain exceptions and stable exit code mappings for ContextProof."""

from __future__ import annotations


class ContextProofError(Exception):
    """Base exception for ContextProof errors."""

    exit_code: int = 3


class ConfigError(ContextProofError):
    """Invalid or incomplete configuration."""


class ValidationError(ContextProofError):
    """Suite, corpus, or schema validation failure."""


class TokenizerError(ContextProofError):
    """Tokenizer loading, identity, or encoding failure."""


class ContextBuildError(ContextProofError):
    """Context budget or evidence placement cannot be satisfied."""


class TargetError(ContextProofError):
    """Inference or application endpoint transport/protocol failure."""


class SecurityError(ContextProofError):
    """Blocked unsafe host, redirect, or secret exposure."""


class StorageError(ContextProofError):
    """Run store or baseline persistence failure."""
