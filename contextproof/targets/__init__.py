"""Target adapters package."""

from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse
from contextproof.targets.hermes_agent import HermesAgentTarget
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget, TransportError

__all__ = [
    "BaseTarget",
    "HermesAgentTarget",
    "HttpApplicationTarget",
    "OpenAICompatibleTarget",
    "TargetRequest",
    "TargetResponse",
    "TransportError",
]
