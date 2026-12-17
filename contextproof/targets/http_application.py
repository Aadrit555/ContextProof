"""Generic HTTP application endpoint adapter with JSON-pointer extraction."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from contextproof.config import ApplicationConfig
from contextproof.errors import SecurityError, TargetError
from contextproof.security import ValidatingHTTPTransport, validate_url
from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse
from contextproof.targets.openai_compatible import TransportError, classify_httpx_exception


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


def _validate_target_url(
    url: str,
    config: ApplicationConfig,
    *,
    resolve_dns: bool = True,
) -> None:
    validate_url(
        url,
        allowed_hosts=config.allowed_hosts,
        allow_private_networks=config.allow_private_networks,
        allow_loopback=False,
        resolve_dns=resolve_dns,
    )


def _render_template_ast(node: Any, replacements: dict[str, str]) -> Any:
    """Recursively substitute template placeholders across parsed JSON structures."""
    if isinstance(node, str):
        out = node
        for key, val in replacements.items():
            if key in out:
                out = out.replace(key, val)
        return out
    if isinstance(node, list):
        return [_render_template_ast(item, replacements) for item in node]
    if isinstance(node, dict):
        return {k: _render_template_ast(v, replacements) for k, v in node.items()}
    return node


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
        _validate_target_url(config.url, config, resolve_dns=(transport is None))
        self._template: dict[str, Any] | None = None
        if config.request_template:
            tpl_path = (base_dir or Path.cwd()) / config.request_template
            if not tpl_path.exists():
                raise TargetError(f"Application request_template not found: {tpl_path}")
            self._template = json.loads(tpl_path.read_text(encoding="utf-8"))

        effective_transport = transport
        if effective_transport is None:
            effective_transport = ValidatingHTTPTransport(
                allowed_hosts=config.allowed_hosts,
                allow_private_networks=config.allow_private_networks,
                allow_loopback=False,
                verify=config.verify_tls,
            )

        self._client = httpx.Client(
            timeout=config.timeout_seconds,
            verify=config.verify_tls,
            follow_redirects=False,
            transport=effective_transport,
        )

    def endpoint_identity(self) -> str:
        parsed = urlparse(self.config.url)
        host = parsed.hostname or ""
        port_part = f":{parsed.port}" if parsed.port else ""
        return f"http-app:{parsed.scheme}://{host}{port_part}{parsed.path}"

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
        rendered = _render_template_ast(self._template, replacements)
        if not isinstance(rendered, dict):
            raise TargetError("Application request_template root must render to a JSON object")
        return rendered

    def complete(self, request: TargetRequest) -> TargetResponse:
        headers = {"Content-Type": "application/json"}
        for hk, hv in (self.config.headers or {}).items():
            headers[hk] = hv
        if self.config.auth_bearer_env:
            token = os.environ.get(self.config.auth_bearer_env, "")
            if token:
                headers.setdefault("Authorization", f"Bearer {token}")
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
        except httpx.HTTPError as exc:
            raise classify_httpx_exception(exc) from exc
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
