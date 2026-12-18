"""OpenAI-compatible /v1/chat/completions adapter."""

from __future__ import annotations

import os
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from contextproof.config import ModelConfig
from contextproof.errors import TargetError
from contextproof.security import ValidatingHTTPTransport, load_credential, validate_url
from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse


class TransportError(TargetError):
    """HTTP transport or status error carrying retry metadata."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: float | None = None,
        is_timeout: bool = False,
        is_connect_timeout: bool = False,
        is_transient_transport: bool = False,
        transport_reason: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.is_timeout = is_timeout
        self.is_connect_timeout = is_connect_timeout
        self.is_transient_transport = is_transient_transport
        self.transport_reason = transport_reason


def classify_httpx_exception(exc: httpx.HTTPError) -> TransportError:
    """Classify an httpx.HTTPError into a TransportError with explicit retry provenance."""
    msg = str(exc)
    low = msg.casefold()
    if isinstance(exc, httpx.ConnectTimeout):
        return TransportError(
            f"Connection timed out: {exc}",
            is_timeout=True,
            is_connect_timeout=True,
            is_transient_transport=True,
            transport_reason="connect_timeout",
        )
    if isinstance(exc, httpx.TimeoutException):
        return TransportError(
            f"Request timed out: {exc}",
            is_timeout=True,
            is_connect_timeout=False,
            is_transient_transport=False,
            transport_reason="timeout_ambiguous_post",
        )
    if isinstance(exc, httpx.ConnectError):
        if "refused" in low:
            reason = "connection_refused"
        elif "reset" in low:
            reason = "connection_reset"
        else:
            reason = "connect_error"
        return TransportError(
            f"Connection error: {exc}",
            is_transient_transport=True,
            transport_reason=reason,
        )
    if isinstance(exc, httpx.RemoteProtocolError):
        return TransportError(
            f"Server disconnected unexpectedly: {exc}",
            is_transient_transport=True,
            transport_reason="server_disconnected",
        )
    if isinstance(exc, (httpx.ReadError, httpx.WriteError)):
        reason = "connection_reset" if "reset" in low else "io_transport_error"
        return TransportError(
            f"Transient transport I/O error: {exc}",
            is_transient_transport=True,
            transport_reason=reason,
        )
    return TransportError(
        f"HTTP transport error: {exc}",
        is_transient_transport=False,
        transport_reason="permanent_http_error",
    )


class OpenAICompatibleTarget(BaseTarget):
    """Adapter for OpenAI-compatible POST /v1/chat/completions endpoints."""

    target_kind = "reader"

    def __init__(
        self,
        config: ModelConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        validate_url(
            config.base_url,
            allow_private_networks=config.allow_private_networks,
            allow_loopback=True,
            resolve_dns=(transport is None),
        )
        effective_transport = transport
        if effective_transport is None:
            effective_transport = ValidatingHTTPTransport(
                allow_private_networks=config.allow_private_networks,
                allow_loopback=True,
                verify=config.verify_tls,
            )
        self._client = httpx.Client(
            timeout=config.timeout_seconds,
            verify=config.verify_tls,
            follow_redirects=False,
            transport=effective_transport,
        )

    def endpoint_identity(self) -> str:
        parsed = urlparse(self.config.base_url)
        host = parsed.hostname or ""
        port_part = f":{parsed.port}" if parsed.port else ""
        path = parsed.path.rstrip("/")
        return f"openai-compatible:{parsed.scheme}://{host}{port_part}{path}:{self.config.model}"

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = os.environ.get(self.config.api_key_env, "") or (
            load_credential("contextproof", f"model:{self.config.api_key_env}") or ""
        )
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def complete(self, request: TargetRequest) -> TargetResponse:
        url = f"{self.config.base_url.rstrip('/')}/chat/completions"
        if not url.endswith("/v1/chat/completions") and "/v1/" not in self.config.base_url:
            url = f"{self.config.base_url.rstrip('/')}/v1/chat/completions"

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "top_p": request.top_p,
        }

        start = time.perf_counter()
        try:
            resp = self._client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise classify_httpx_exception(exc) from exc
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if len(resp.content) > self.config.max_response_bytes:
            raise TransportError(
                f"Response exceeded max_response_bytes ({self.config.max_response_bytes})",
                status_code=resp.status_code,
            )

        if resp.status_code >= 400:
            retry_after: float | None = None
            ra_hdr = resp.headers.get("Retry-After")
            if ra_hdr:
                try:
                    retry_after = float(ra_hdr)
                except ValueError:
                    retry_after = None
            raise TransportError(
                f"Endpoint returned HTTP {resp.status_code}",
                status_code=resp.status_code,
                retry_after=retry_after,
            )

        try:
            data = resp.json()
        except ValueError as exc:
            raise TransportError(
                f"Invalid JSON response from endpoint: {exc}",
                status_code=resp.status_code,
            ) from exc

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise TransportError(
                "Response missing non-empty 'choices' array",
                status_code=resp.status_code,
            )
        msg = choices[0].get("message") or {}
        content = msg.get("content")
        if content is not None and not isinstance(content, str):
            content = str(content)

        usage = data.get("usage") or {}
        in_tok = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        out_tok = usage.get("completion_tokens") if isinstance(usage, dict) else None
        runtime = data.get("runtime") if isinstance(data.get("runtime"), dict) else {}
        served_model = runtime.get("model") or data.get("model")
        served_provider = runtime.get("provider")
        route_source = runtime.get("route_source")

        return TargetResponse(
            answer_text=content,
            evidence_ids=None,
            retrieved_ids=None,
            server_input_tokens=int(in_tok) if isinstance(in_tok, int) else None,
            server_output_tokens=int(out_tok) if isinstance(out_tok, int) else None,
            latency_ms=round(elapsed_ms, 2),
            status_code=resp.status_code,
            served_provider=str(served_provider) if served_provider else None,
            served_model=str(served_model) if served_model else None,
            route_source=str(route_source) if route_source else None,
            raw_payload=data,
        )

    def close(self) -> None:
        self._client.close()
