"""Generic HTTP JSON-trace agent bridge adapter implementing BaseTarget."""

from __future__ import annotations

import os
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from contextproof.models import AgentTraceSummary, ToolCallRecord
from contextproof.security import ValidatingHTTPTransport, validate_url
from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse
from contextproof.targets.openai_compatible import TransportError, classify_httpx_exception


class GenericAgentHTTPTarget(BaseTarget):
    """Generic HTTP bridge adapter for custom / LangGraph / OpenAI-Agents JSON endpoints."""

    target_kind = "agent_bridge"

    def __init__(
        self,
        url: str,
        *,
        api_key_env: str = "CONTEXTPROOF_API_KEY",
        allow_private_networks: bool = True,
        timeout_seconds: float = 90.0,
        verify_tls: bool = True,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.url = url
        self.api_key_env = api_key_env
        validate_url(
            url,
            allow_private_networks=allow_private_networks,
            allow_loopback=True,
            resolve_dns=(transport is None),
        )
        effective_transport = transport
        if effective_transport is None:
            effective_transport = ValidatingHTTPTransport(
                allow_private_networks=allow_private_networks,
                allow_loopback=True,
                verify=verify_tls,
            )
        self._client = httpx.Client(
            timeout=timeout_seconds,
            verify=verify_tls,
            follow_redirects=False,
            transport=effective_transport,
        )

    def endpoint_identity(self) -> str:
        parsed = urlparse(self.url)
        host = parsed.hostname or ""
        port = f":{parsed.port}" if parsed.port else ""
        return f"agent-bridge:{parsed.scheme}://{host}{port}{parsed.path}"

    def describe_capabilities(self) -> dict[str, Any]:
        return {
            "target_kind": self.target_kind,
            "supports_tool_trace_array": True,
            "supports_runs": False,
        }

    def complete(self, request: TargetRequest) -> TargetResponse:
        headers = {"Content-Type": "application/json"}
        tok = os.environ.get(self.api_key_env, "")
        if tok:
            headers["Authorization"] = f"Bearer {tok}"

        turns = (
            list(request.agent_spec.turns)
            if (request.agent_spec is not None and request.agent_spec.turns)
            else [request.user_prompt]
        )
        body = {
            "question": request.question,
            "turns": turns,
            "instructions": request.system_prompt,
            "case_id": request.case_id,
            "variant_key": request.variant_key,
        }
        start = time.perf_counter()
        try:
            resp = self._client.post(self.url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise classify_httpx_exception(exc) from exc
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

        if resp.status_code >= 400:
            raise TransportError(
                f"Generic agent bridge returned HTTP {resp.status_code}",
                status_code=resp.status_code,
            )
        data = resp.json()
        raw_calls = data.get("tool_calls")
        tool_calls: list[ToolCallRecord] = []
        if isinstance(raw_calls, list):
            for idx, item in enumerate(raw_calls, start=1):
                if isinstance(item, dict):
                    tool_calls.append(
                        ToolCallRecord(
                            tool_name=str(item.get("tool_name") or item.get("name") or "unknown"),
                            arguments=item.get("arguments"),
                            output=str(item["output"]) if item.get("output") is not None else None,
                            is_error=bool(item.get("is_error", False)),
                            call_id=item.get("call_id"),
                            seq=idx,
                        )
                    )
        trace = AgentTraceSummary(
            terminal_status=str(data.get("status") or "completed"),
            turn_count=len(turns),
            tool_calls=tool_calls,
            trace_completeness="full" if isinstance(raw_calls, list) else "unavailable",
        )
        usage = data.get("usage") or {}
        return TargetResponse(
            answer_text=str(data["answer"]) if data.get("answer") is not None else None,
            server_input_tokens=usage.get("input_tokens"),
            server_output_tokens=usage.get("output_tokens"),
            latency_ms=elapsed_ms,
            status_code=resp.status_code,
            served_model=data.get("model"),
            agent_trace=trace,
            raw_payload=data,
        )

    def close(self) -> None:
        self._client.close()
