"""Target adapter interfaces and normalized request/response types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TargetRequest:
    variant_key: str
    case_id: str
    question: str
    system_prompt: str
    user_prompt: str
    rendered_context: str
    max_tokens: int = 256
    temperature: float = 0.0
    top_p: float = 1.0
    trial_index: int = 1
    run_id: str | None = None
    agent_spec: Any = None


@dataclass
class TargetResponse:
    answer_text: str | None
    evidence_ids: list[str] | None = None
    retrieved_ids: list[str] | None = None
    server_input_tokens: int | None = None
    server_output_tokens: int | None = None
    latency_ms: float = 0.0
    status_code: int | None = None
    served_provider: str | None = None
    served_model: str | None = None
    route_source: str | None = None
    agent_trace: Any = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


class BaseTarget(ABC):
    """Abstract inference or application endpoint adapter."""

    target_kind: str = "base"

    @abstractmethod
    def endpoint_identity(self) -> str:
        """Return safe endpoint identifier without secrets."""

    @abstractmethod
    def complete(self, request: TargetRequest) -> TargetResponse:
        """Execute a single request and return normalized TargetResponse."""

    def describe_capabilities(self) -> dict[str, Any]:
        """Return declared or probed capabilities for this target."""
        return {"target_kind": self.target_kind}

    def close(self) -> None:
        """Release underlying HTTP/transport resources."""
        return None
