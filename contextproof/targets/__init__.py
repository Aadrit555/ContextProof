"""Target adapters package."""

from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse
from contextproof.targets.conformance import assert_adapter_conformance
from contextproof.targets.generic_agent import GenericAgentHTTPTarget
from contextproof.targets.hermes_agent import HermesAgentTarget
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget, TransportError

__all__ = [
    "BaseTarget",
    "GenericAgentHTTPTarget",
    "HermesAgentTarget",
    "HttpApplicationTarget",
    "OpenAICompatibleTarget",
    "TargetRequest",
    "TargetResponse",
    "TransportError",
    "assert_adapter_conformance",
]
