"""Hermes Agent gateway capability negotiation and read-only local target discovery."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field

from contextproof.security import load_credential


class HermesCapabilities(BaseModel):
    """Parsed capability surface from Hermes GET /v1/capabilities."""

    platform: str = "hermes-agent"
    model: str = "hermes-agent"
    auth_required: bool = True
    features: dict[str, bool] = Field(default_factory=dict)
    endpoints: dict[str, Any] = Field(default_factory=dict)
    session_key_header: str | None = None
    skills: list[dict[str, Any]] = Field(default_factory=list)
    toolsets: list[dict[str, Any]] = Field(default_factory=list)

    @property
    def supports_runs(self) -> bool:
        return bool(
            self.features.get("run_submission")
            and self.features.get("run_status")
            and ("runs" in self.endpoints or not self.endpoints)
        )

    @property
    def supports_run_events(self) -> bool:
        return bool(self.features.get("run_events_sse"))

    @property
    def supports_run_stop(self) -> bool:
        return bool(self.features.get("run_stop"))

    @property
    def supports_run_approval(self) -> bool:
        return bool(self.features.get("run_approval") or "run_approval" in self.endpoints)

    @property
    def supports_unknown_resolution(self) -> bool:
        return bool(
            self.features.get("run_unknown_resolution")
            or "run_unknown_resolution" in self.endpoints
        )

    @property
    def supports_sessions(self) -> bool:
        return bool(
            self.features.get("session_messages")
            or "session_messages" in self.endpoints
            or any(k.startswith("session") for k in self.features)
        )


@dataclass
class DiscoveredTarget:
    """Read-only local endpoint discovery descriptor."""

    kind: str
    url: str
    status: str
    auth_required: bool = False
    models: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def profile_api_path(profile: str | None, route: str) -> str:
    """Prefix Hermes multi-profile routes cleanly (/p/<profile>/v1/...)."""
    clean_route = route if route.startswith("/") else f"/{route}"
    if profile and profile.strip() and profile.strip() != "default":
        return f"/p/{profile.strip()}{clean_route}"
    return clean_route


def resolve_hermes_token(api_key_env: str, profile: str | None = None) -> str:
    """Resolve Hermes bearer token from env var or OS keyring without mutating state."""
    token = os.environ.get(api_key_env, "")
    if token:
        return token
    account = f"hermes:{profile or 'default'}"
    return load_credential("contextproof", account) or ""


def fetch_hermes_capabilities(
    client: httpx.Client,
    base_url: str,
    *,
    profile: str | None = None,
    headers: dict[str, str] | None = None,
) -> HermesCapabilities:
    """Query GET /v1/capabilities plus optional /v1/skills and /v1/toolsets."""
    root = base_url.rstrip("/")
    cap_url = root + profile_api_path(profile, "/v1/capabilities")
    resp = client.get(cap_url, headers=headers or {})
    if resp.status_code == 404:
        return HermesCapabilities(
            features={"chat_completions": True},
            endpoints={},
        )
    resp.raise_for_status()
    payload = resp.json()
    caps = HermesCapabilities(
        platform=str(payload.get("platform") or "hermes-agent"),
        model=str(payload.get("model") or "hermes-agent"),
        auth_required=bool((payload.get("auth") or {}).get("required", True)),
        features={k: bool(v) for k, v in (payload.get("features") or {}).items()},
        endpoints=dict(payload.get("endpoints") or {}),
        session_key_header=payload.get("session_key_header"),
    )

    if headers and "Authorization" in headers:
        for attr, route in (("skills", "/v1/skills"), ("toolsets", "/v1/toolsets")):
            try:
                r = client.get(root + profile_api_path(profile, route), headers=headers)
                if r.status_code == 200 and isinstance(r.json(), list):
                    setattr(caps, attr, r.json())
            except httpx.HTTPError:
                continue
    return caps


def discover_local_targets(*, timeout_seconds: float = 0.5) -> list[DiscoveredTarget]:
    """Perform read-only probes strictly on known localhost ports (no subnet scanning)."""
    found: list[DiscoveredTarget] = []

    # 1. Hermes API server default loopback port (127.0.0.1:8642)
    hermes_url = os.environ.get("HERMES_API_SERVER_URL", "http://127.0.0.1:8642").rstrip("/")
    try:
        r = httpx.get(f"{hermes_url}/v1/health", timeout=timeout_seconds)
        if r.status_code < 500:
            found.append(
                DiscoveredTarget(
                    kind="hermes_agent",
                    url=hermes_url,
                    status="reachable" if r.status_code == 200 else f"http_{r.status_code}",
                    auth_required=True,
                    notes=["Hermes API server health endpoint responded on loopback."],
                )
            )
    except httpx.HTTPError:
        hermes_home = Path.home() / ".hermes"
        if hermes_home.is_dir():
            found.append(
                DiscoveredTarget(
                    kind="hermes_agent",
                    url=hermes_url,
                    status="installed_api_disabled",
                    auth_required=True,
                    notes=[
                        "Detected ~/.hermes directory, but API server is not listening on 127.0.0.1:8642. "
                        "Enable API_SERVER_ENABLED=true and API_SERVER_KEY in ~/.hermes/.env, "
                        "then run `hermes gateway`."
                    ],
                )
            )

    # 2. Ollama loopback port (127.0.0.1:11434)
    ollama_url = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    if not ollama_url.startswith("http"):
        ollama_url = f"http://{ollama_url}"
    try:
        r = httpx.get(f"{ollama_url}/api/tags", timeout=timeout_seconds)
        if r.status_code == 200:
            models = [m.get("name", "") for m in (r.json().get("models") or []) if m.get("name")]
            found.append(
                DiscoveredTarget(
                    kind="reader",
                    url=f"{ollama_url}/v1",
                    status="reachable",
                    auth_required=False,
                    models=models,
                    notes=[f"Ollama detected with {len(models)} local model(s)."],
                )
            )
    except httpx.HTTPError:
        pass

    return found


def preview_hermes_env_enable(api_key: str, *, port: int = 8642) -> str:
    """Return an explicit non-destructive setup snippet/diff without editing ~/.hermes/.env."""
    return (
        "# Add to ~/.hermes/.env (back up original to ~/.hermes/.env.bak first):\n"
        "API_SERVER_ENABLED=true\n"
        "API_SERVER_HOST=127.0.0.1\n"
        f"API_SERVER_PORT={port}\n"
        f"API_SERVER_KEY={api_key}\n"
        "# Then start: hermes gateway\n"
    )
