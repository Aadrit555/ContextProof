"""Adapter conformance test contract shared across all BaseTarget implementations."""

from __future__ import annotations

from collections.abc import Callable

from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse


def assert_adapter_conformance(
    build_ok_target: Callable[[], BaseTarget],
    *,
    forbidden_secret: str = "secret-token-should-not-leak",
) -> TargetResponse:
    """Verify BaseTarget identity hygiene, capabilities mapping, request execution, and close()."""
    target = build_ok_target()
    try:
        ident = target.endpoint_identity()
        assert ident and isinstance(ident, str)
        assert forbidden_secret not in ident
        assert "?" not in ident

        caps = target.describe_capabilities()
        assert isinstance(caps, dict)
        assert caps.get("target_kind") == target.target_kind

        req = TargetRequest(
            variant_key="conformance::v1",
            case_id="CONF-1",
            question="Health check question?",
            system_prompt="Be concise.",
            user_prompt="Health check question?",
            rendered_context="Fact: value=45",
        )
        res = target.complete(req)
        assert isinstance(res, TargetResponse)
        assert res.latency_ms >= 0.0
        return res
    finally:
        target.close()
