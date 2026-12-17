"""Native Hermes Agent adapter using capability negotiation, /v1/runs, SSE, and sessions."""

from __future__ import annotations

import contextlib
import time
import uuid
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

import httpx

from contextproof.config import HermesConfig
from contextproof.errors import TargetError
from contextproof.models import AgentTraceSummary
from contextproof.security import ValidatingHTTPTransport, validate_url
from contextproof.targets.base import BaseTarget, TargetRequest, TargetResponse
from contextproof.targets.hermes_discovery import (
    HermesCapabilities,
    fetch_hermes_capabilities,
    profile_api_path,
    resolve_hermes_token,
)
from contextproof.targets.hermes_events import (
    HermesSSEEvent,
    extract_trace_from_messages,
    extract_trace_from_sse,
    parse_sse_lines,
)
from contextproof.targets.openai_compatible import TransportError, classify_httpx_exception

_TERMINAL_RUN_STATUSES = {"completed", "failed", "cancelled", "interrupted"}


class HermesAgentTarget(BaseTarget):
    """Adapter for NousResearch Hermes Agent API Server (/v1/runs + SSE + /api/sessions)."""

    target_kind = "hermes_agent"

    def __init__(
        self,
        config: HermesConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        on_event: Callable[[HermesSSEEvent], None] | None = None,
        approval_callback: Callable[[dict[str, Any]], str] | None = None,
        poll_interval_seconds: float = 0.25,
    ) -> None:
        self.config = config
        self._on_event = on_event
        self._approval_callback = approval_callback
        self._poll_interval = poll_interval_seconds
        self._capabilities: HermesCapabilities | None = None
        self._session_group_map: dict[str, str] = {}
        self._active_run_ids: set[str] = set()

        validate_url(
            config.url,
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
        parsed = urlparse(self.config.url)
        host = parsed.hostname or ""
        port_part = f":{parsed.port}" if parsed.port else ""
        prof = f"/p/{self.config.profile}" if self.config.profile else ""
        model = self.config.model or "hermes-agent"
        return f"hermes-agent:{parsed.scheme}://{host}{port_part}{prof}:{model}"

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        token = resolve_hermes_token(self.config.api_key_env, self.config.profile)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if extra:
            headers.update(extra)
        return headers

    def _url(self, route: str) -> str:
        return self.config.url.rstrip("/") + profile_api_path(self.config.profile, route)

    def ensure_capabilities(self) -> HermesCapabilities:
        """Negotiate runtime capabilities via GET /v1/capabilities."""
        if self._capabilities is None:
            try:
                self._capabilities = fetch_hermes_capabilities(
                    self._client,
                    self.config.url,
                    profile=self.config.profile,
                    headers=self._headers(),
                )
            except httpx.HTTPError as exc:
                raise classify_httpx_exception(exc) from exc
        return self._capabilities

    def describe_capabilities(self) -> dict[str, Any]:
        caps = self.ensure_capabilities()
        return {
            "target_kind": self.target_kind,
            "platform": caps.platform,
            "model": caps.model,
            "supports_runs": caps.supports_runs,
            "supports_run_events": caps.supports_run_events,
            "supports_run_stop": caps.supports_run_stop,
            "supports_run_approval": caps.supports_run_approval,
            "supports_unknown_resolution": caps.supports_unknown_resolution,
            "supports_sessions": caps.supports_sessions,
            "skills_count": len(caps.skills),
            "toolsets_count": len(caps.toolsets),
        }

    def _create_or_get_session(self, request: TargetRequest, caps: HermesCapabilities) -> str | None:
        if not caps.supports_sessions:
            return None
        spec = request.agent_spec
        group = spec.session_group if spec is not None else None
        if group and group in self._session_group_map:
            return self._session_group_map[group]

        session_title = f"cp-{request.run_id or 'local'}-{request.case_id}-{uuid.uuid4().hex[:6]}"
        try:
            resp = self._client.post(
                self._url("/api/sessions"),
                json={"title": session_title},
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            raise classify_httpx_exception(exc) from exc
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise TransportError(
                f"Failed to create Hermes API session (HTTP {resp.status_code})",
                status_code=resp.status_code,
            )
        data = resp.json()
        sid = str(data.get("id") or data.get("session_id") or "")
        if sid and group:
            self._session_group_map[group] = sid
        return sid or None

    def _resolve_pending_control(
        self, run_id: str, control: dict[str, Any], allow_interactive: bool
    ) -> tuple[bool, bool]:
        """Resolve canonical approval/clarify control; returns (resolved, denied)."""
        prompt_id = control.get("prompt_id") or control.get("request_id")
        gen = control.get("execution_generation")
        if not prompt_id or gen is None:
            return False, False

        choice = "deny"
        if allow_interactive and self._approval_callback is not None:
            picked = self._approval_callback(control)
            choice = "once" if picked == "once" else "deny"

        try:
            resp = self._client.post(
                self._url(f"/v1/runs/{run_id}/approval"),
                json={"request_id": prompt_id, "execution_generation": gen, "choice": choice},
                headers=self._headers(),
            )
        except httpx.HTTPError:
            return False, choice == "deny"
        return resp.status_code < 400, choice == "deny"

    def _acknowledge_unknown(self, run_id: str, run_data: dict[str, Any], caps: HermesCapabilities) -> None:
        if not caps.supports_unknown_resolution:
            return
        adm_id = run_data.get("admission_id")
        gen = run_data.get("execution_generation")
        if not adm_id or gen is None:
            return
        with contextlib.suppress(httpx.HTTPError):
            self._client.post(
                self._url(f"/v1/runs/{run_id}/resolve-unknown"),
                json={"admission_id": adm_id, "execution_generation": int(gen)},
                headers=self._headers(),
            )

    def stop_run(self, run_id: str, *, poll_timeout: float = 10.0) -> str:
        """Stop an in-flight Hermes run and wait for server terminal settlement."""
        try:
            self._client.post(self._url(f"/v1/runs/{run_id}/stop"), headers=self._headers())
        except httpx.HTTPError:
            return "stopping"

        deadline = time.monotonic() + poll_timeout
        while time.monotonic() < deadline:
            try:
                r = self._client.get(self._url(f"/v1/runs/{run_id}"), headers=self._headers())
                if r.status_code == 200:
                    st = str(r.json().get("status") or "")
                    if st in _TERMINAL_RUN_STATUSES or st == "unknown":
                        return st
            except httpx.HTTPError:
                break
            time.sleep(min(0.2, self._poll_interval))
        return "stopping"

    def stop_all_active(self) -> None:
        """Interrupt any currently tracked active Hermes runs."""
        for rid in list(self._active_run_ids):
            self.stop_run(rid)
            self._active_run_ids.discard(rid)

    def _collect_sse_events(self, run_id: str) -> tuple[list[HermesSSEEvent], list[str]]:
        events: list[HermesSSEEvent] = []
        notes: list[str] = []
        try:
            with self._client.stream(
                "GET",
                self._url(f"/v1/runs/{run_id}/events"),
                headers=self._headers(),
            ) as stream_resp:
                if stream_resp.status_code >= 400:
                    notes.append(f"SSE stream returned HTTP {stream_resp.status_code}.")
                    return events, notes
                for ev in parse_sse_lines(stream_resp.iter_lines()):
                    events.append(ev)
                    if self._on_event is not None:
                        self._on_event(ev)
        except httpx.HTTPError as exc:
            notes.append(f"SSE stream interrupted: {type(exc).__name__}")
        return events, notes

    def _run_native_turn(
        self,
        *,
        prompt: str,
        instructions: str | None,
        session_id: str | None,
        session_key: str | None,
        idempotency_key: str,
        caps: HermesCapabilities,
        max_wall_seconds: float,
        allow_approval_prompt: bool,
    ) -> tuple[dict[str, Any], list[HermesSSEEvent], int, int]:
        payload: dict[str, Any] = {"input": prompt}
        if instructions:
            payload["instructions"] = instructions
        if session_id:
            payload["session_id"] = session_id
        if self.config.model:
            payload["model"] = self.config.model
        if self.config.provider:
            payload["provider"] = self.config.provider

        extra_hdrs = {"Idempotency-Key": idempotency_key}
        if session_key:
            extra_hdrs["X-Hermes-Session-Key"] = session_key

        try:
            submit_resp = self._client.post(
                self._url("/v1/runs"),
                json=payload,
                headers=self._headers(extra_hdrs),
            )
        except httpx.HTTPError as exc:
            raise classify_httpx_exception(exc) from exc

        if submit_resp.status_code >= 400:
            ra_hdr = submit_resp.headers.get("Retry-After")
            retry_after = None
            if ra_hdr:
                try:
                    retry_after = float(ra_hdr)
                except ValueError:
                    retry_after = None
            raise TransportError(
                f"Hermes /v1/runs returned HTTP {submit_resp.status_code}",
                status_code=submit_resp.status_code,
                retry_after=retry_after,
            )

        run_id = str(submit_resp.json().get("run_id") or "")
        if not run_id:
            raise TargetError("Hermes /v1/runs missing 'run_id'")

        self._active_run_ids.add(run_id)
        sse_events: list[HermesSSEEvent] = []
        sse_notes: list[str] = []
        approvals_req = 0
        approvals_den = 0
        deadline = time.monotonic() + max_wall_seconds
        seen_prompts: set[str] = set()

        try:
            if caps.supports_run_events:
                sse_events, sse_notes = self._collect_sse_events(run_id)

            while True:
                if time.monotonic() > deadline:
                    self.stop_run(run_id)
                    raise TransportError(
                        f"Hermes run {run_id} exceeded max_wall_seconds={max_wall_seconds}",
                        is_timeout=True,
                        transport_reason="timeout_ambiguous_post",
                    )

                try:
                    poll_resp = self._client.get(
                        self._url(f"/v1/runs/{run_id}"), headers=self._headers()
                    )
                except httpx.HTTPError as exc:
                    raise classify_httpx_exception(exc) from exc

                if poll_resp.status_code >= 400:
                    raise TransportError(
                        f"Hermes run status poll HTTP {poll_resp.status_code}",
                        status_code=poll_resp.status_code,
                    )

                run_data: dict[str, Any] = poll_resp.json()
                status = str(run_data.get("status") or "")

                if status == "waiting_for_approval" or run_data.get("pending_controls"):
                    allow_int = (
                        self.config.approval_policy == "interactive" or allow_approval_prompt
                    )
                    for ctrl in run_data.get("pending_controls") or []:
                        pid = str(ctrl.get("prompt_id") or ctrl.get("request_id") or "")
                        if pid and pid not in seen_prompts:
                            seen_prompts.add(pid)
                            approvals_req += 1
                            _, denied = self._resolve_pending_control(run_id, ctrl, allow_int)
                            if denied:
                                approvals_den += 1

                if status == "unknown":
                    self._acknowledge_unknown(run_id, run_data, caps)
                    raise TransportError(
                        f"Hermes run {run_id} entered status='unknown' after owner restart",
                        transport_reason="hermes_unknown_run",
                    )

                if status in _TERMINAL_RUN_STATUSES:
                    return run_data, sse_events, sse_notes, approvals_req, approvals_den

                time.sleep(self._poll_interval)
        finally:
            self._active_run_ids.discard(run_id)

    def _complete_chat_fallback(self, request: TargetRequest, start: float) -> TargetResponse:
        payload: dict[str, Any] = {
            "model": self.config.model or "hermes-agent",
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        try:
            resp = self._client.post(
                self._url("/v1/chat/completions"), json=payload, headers=self._headers()
            )
        except httpx.HTTPError as exc:
            raise classify_httpx_exception(exc) from exc
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        if resp.status_code >= 400:
            raise TransportError(
                f"Hermes fallback chat HTTP {resp.status_code}",
                status_code=resp.status_code,
            )
        data = resp.json()
        choices = data.get("choices") or [{}]
        content = ((choices[0] or {}).get("message") or {}).get("content")
        usage = data.get("usage") or {}
        runtime = data.get("runtime") if isinstance(data.get("runtime"), dict) else {}
        trace = AgentTraceSummary(
            trace_completeness="unavailable",
            notes=["Fallback /v1/chat/completions path; /v1/runs not supported by target."],
        )
        return TargetResponse(
            answer_text=str(content) if content is not None else None,
            server_input_tokens=usage.get("prompt_tokens"),
            server_output_tokens=usage.get("completion_tokens"),
            latency_ms=elapsed_ms,
            status_code=resp.status_code,
            served_provider=runtime.get("provider"),
            served_model=runtime.get("model") or data.get("model"),
            route_source=runtime.get("route_source"),
            agent_trace=trace,
            raw_payload=data,
        )

    def complete(self, request: TargetRequest) -> TargetResponse:
        start = time.perf_counter()
        caps = self.ensure_capabilities()
        if not caps.supports_runs:
            return self._complete_chat_fallback(request, start)

        spec = request.agent_spec
        turns = list(spec.turns) if (spec is not None and spec.turns) else [request.user_prompt]
        max_wall = spec.max_wall_seconds if spec is not None else self.config.max_wall_seconds
        allow_app = spec.allow_approval_prompt if spec is not None else False

        session_id = self._create_or_get_session(request, caps)
        session_key = (
            f"cp-key:{request.run_id or 'local'}:{spec.session_group}"
            if (spec is not None and spec.session_group)
            else f"cp-key:{request.run_id or 'local'}:{request.variant_key}"
        )

        last_run: dict[str, Any] = {}
        all_sse: list[HermesSSEEvent] = []
        all_notes: list[str] = []
        total_req = 0
        total_den = 0

        for idx, turn_prompt in enumerate(turns, start=1):
            idem = f"cp:{request.run_id or 'local'}:{request.variant_key}:t{request.trial_index}:m{idx}"
            run_data, sse_evs, sse_notes, req_cnt, den_cnt = self._run_native_turn(
                prompt=turn_prompt,
                instructions=request.system_prompt or None,
                session_id=session_id,
                session_key=session_key,
                idempotency_key=idem,
                caps=caps,
                max_wall_seconds=max_wall,
                allow_approval_prompt=allow_app,
            )
            last_run = run_data
            all_sse.extend(sse_evs)
            all_notes.extend(sse_notes)
            total_req += req_cnt
            total_den += den_cnt

        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        remote_run_id = str(last_run.get("run_id") or "")
        effective_sid = str(last_run.get("session_id") or session_id or "")
        sse_trace = extract_trace_from_sse(
            all_sse, remote_run_id=remote_run_id, session_id=effective_sid or None
        )
        sse_trace.approvals_requested = max(sse_trace.approvals_requested, total_req)
        sse_trace.approvals_denied = total_den
        sse_trace.terminal_status = str(last_run.get("status") or sse_trace.terminal_status)
        if all_notes:
            sse_trace.notes.extend(all_notes)

        final_trace = sse_trace
        if effective_sid and caps.supports_sessions:
            try:
                msg_resp = self._client.get(
                    self._url(
                        f"/api/sessions/{effective_sid}/messages"
                        "?include_compacted=true&inline_images=false"
                    ),
                    headers=self._headers(),
                )
                if msg_resp.status_code == 200:
                    payload = msg_resp.json()
                    msgs = payload if isinstance(payload, list) else payload.get("messages", [])
                    final_trace = extract_trace_from_messages(
                        msgs,
                        remote_run_id=remote_run_id,
                        session_id=effective_sid,
                        sse_summary=sse_trace,
                    )
                    if all_notes:
                        final_trace.notes.extend(all_notes)
                else:
                    sse_trace.notes.append(
                        f"Session transcript fetch returned HTTP {msg_resp.status_code}."
                    )
            except httpx.HTTPError as exc:
                sse_trace.notes.append(
                    f"Session transcript fetch failed: {type(exc).__name__}"
                )

        usage = last_run.get("usage") or {}
        runtime = last_run.get("runtime") if isinstance(last_run.get("runtime"), dict) else {}
        output_text = last_run.get("output")
        return TargetResponse(
            answer_text=str(output_text) if output_text is not None else None,
            server_input_tokens=usage.get("input_tokens"),
            server_output_tokens=usage.get("output_tokens"),
            latency_ms=elapsed_ms,
            status_code=200,
            served_provider=runtime.get("provider"),
            served_model=runtime.get("model") or last_run.get("model"),
            route_source=runtime.get("route_source"),
            agent_trace=final_trace,
            raw_payload=last_run,
        )

    def close(self) -> None:
        self._client.close()
