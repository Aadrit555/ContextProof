"""Conservative retry classification for inference and application targets."""

from __future__ import annotations

from contextproof.targets.openai_compatible import TransportError

TRANSIENT_SERVER_CODES = {502, 503, 504}


def classify_retry(error: Exception) -> tuple[bool, str]:
    """Return (is_retryable_by_nature, reason_code)."""
    if isinstance(error, TransportError):
        if error.is_transient_transport:
            return True, error.transport_reason or "transient_transport"
        if error.is_timeout:
            return False, "timeout_ambiguous_post"
        if error.status_code == 429:
            return True, "rate_limited"
        if error.status_code in TRANSIENT_SERVER_CODES:
            return True, f"transient_{error.status_code}"
        if error.status_code is not None and 400 <= error.status_code < 500:
            return False, f"client_error_{error.status_code}"
        if error.transport_reason:
            return False, error.transport_reason
    return False, "non_retryable"


def retry_allowed(
    target_kind: str,
    error: Exception,
    attempt: int,
    *,
    max_retries: int = 2,
    allow_post_retry: bool = False,
    has_idempotency_key: bool = False,
) -> tuple[bool, str, float]:
    """Decide whether a retry is permitted and return (allowed, reason, delay_seconds)."""
    if attempt > max_retries:
        return False, "max_retries_exceeded", 0.0

    retryable, reason = classify_retry(error)
    if not retryable:
        return False, reason, 0.0

    if target_kind == "application" and not (allow_post_retry or has_idempotency_key):
        return False, "application_post_no_idempotency", 0.0

    delay = min(10.0, 0.5 * (2 ** (attempt - 1)))
    if isinstance(error, TransportError) and error.retry_after is not None:
        delay = min(30.0, max(0.1, error.retry_after))
    return True, reason, delay
