"""Generic HTTP application endpoint adapter with JSON-pointer extraction."""

from __future__ import annotations

import ipaddress
import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from contextproof.config import ApplicationConfig
from contextproof.errors import SecurityError, TargetError
from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse
from contextproof.targets.openai_compatible import TransportError


def resolve_json_pointer(payload: Any, pointer: str | None) -> Any:
    """Resolve an RFC 6901 JSON pointer (e.g. '/answer' or '/data/sources')."""
    if not pointer:
        return None
    if pointer == "/":
        return payload
    if not pointer.startswith("/"):
        raise TargetError(f"JSON pointer must start with '/': {pointer}")
    cur = payload
    for raw_part in pointer.lstrip("/").split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return cur


def _validate_target_url(url: str, config: ApplicationConfig) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise SecurityError(f"Unsupported application URL scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise SecurityError("Application URL missing hostname")

    if config.allowed_hosts and host not in config.allowed_hosts:
        raise SecurityError(
            f"Application host '{host}' is not in configured allowed_hosts"
        )

    if not config.allow_private_networks:
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                raise SecurityError(
                    f"Blocked private/metadata IP target '{host}'. "
                    "Set allow_private_networks: true for local testing."
                )
        except ValueError:
            pass


class HttpApplicationTarget(BaseTarget):
    """Adapter for developer HTTP application endpoints."""

    target_kind = "application"

    def __init__(
        self,
        config: ApplicationConfig,
        *,
        base_dir: Path | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        _validate_target_url(config.url, config)
        self._template: dict[str, Any] | None = None
        if config.request_template:
            tpl_path = (base_dir or Path.cwd()) / config.request_template
            if not tpl_path.exists():
                raise TargetError(f"Application request_template not found: {tpl_path}")
            self._template = json.loads(tpl_path.read_text(encoding="utf-8"))

        self._client = httpx.Client(
            timeout=config.timeout_seconds,
            verify=config.verify_tls,
            follow_redirects=False,
            transport=transport,
        )

    def endpoint_identity(self) -> str:
        parsed = urlparse(self.config.url)
        return f"http-app:{parsed.scheme}://{parsed.netloc}{parsed.path}"

    def _build_body(self, request: TargetRequest) -> dict[str, Any]:
        if self._template is None:
            body: dict[str, Any] = {"question": request.question}
            if self.config.accepts_injected_context:
                body["context"] = request.rendered_context
            return body

        replacements = {
            "{{question}}": request.question,
            "{{context}}": request.rendered_context if self.config.accepts_injected_context else "",
            "{{case_id}}": request.case_id,
            "{{variant_key}}": request.variant_key,
        }
        serialized = json.dumps(self._template)
        for key, val in replacements.items():
            serialized = serialized.replace(key, json.dumps(val)[1:-1])
        return dict(json.loads(serialized))

    def complete(self, request: TargetRequest) -> TargetResponse:
        headers = {"Content-Type": "application/json"}
        if self.config.idempotency_key_header:
            headers[self.config.idempotency_key_header] = request.variant_key

        body = self._build_body(request)
        start = time.perf_counter()
        try:
            resp = self._client.request(
                self.config.method.upper(),
                self.config.url,
                json=body,
                headers=headers,
            )
        except httpx.TimeoutException as exc:
            raise TransportError(f"Application request timed out: {exc}", is_timeout=True) from exc
        except httpx.HTTPError as exc:
            raise TransportError(f"Application HTTP error: {exc}") from exc
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if resp.is_redirect:
            raise SecurityError("Blocked unsafe redirect from application endpoint")

        if len(resp.content) > self.config.max_response_bytes:
            raise TransportError(
                f"Application response exceeded {self.config.max_response_bytes} bytes",
                status_code=resp.status_code,
            )

        if resp.status_code >= 400:
            raise TransportError(
                f"Application endpoint returned HTTP {resp.status_code}",
                status_code=resp.status_code,
            )

        try:
            data = resp.json()
        except ValueError as exc:
            raise TransportError(
                f"Application response is not valid JSON: {exc}",
                status_code=resp.status_code,
            ) from exc

        answer = resolve_json_pointer(data, self.config.answer_json_pointer)
        raw_ev = resolve_json_pointer(data, self.config.evidence_ids_json_pointer)
        raw_ret = resolve_json_pointer(data, self.config.retrieved_ids_json_pointer)

        evidence_ids = [str(x) for x in raw_ev] if isinstance(raw_ev, list) else None
        retrieved_ids = [str(x) for x in raw_ret] if isinstance(raw_ret, list) else None

        return TargetResponse(
            answer_text=str(answer) if answer is not None else None,
            evidence_ids=evidence_ids,
            retrieved_ids=retrieved_ids,
            server_input_tokens=None,
            server_output_tokens=None,
            latency_ms=round(elapsed_ms, 2),
            status_code=resp.status_code,
            raw_payload=data if isinstance(data, dict) else {"data": data},
        )

    def close(self) -> None:
        self._client.close()
