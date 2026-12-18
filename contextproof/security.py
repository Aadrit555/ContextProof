"""Security controls: SSRF connect-time IP pinning, secret scrubbing, and keyring store."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from typing import Any
from urllib.parse import urlparse

import httpx

from contextproof.errors import SecurityError, TargetError

_SECRET_KEYS = {
    "authorization",
    "api_key",
    "apikey",
    "token",
    "secret",
    "password",
    "x-api-key",
    "x-contextproof-token",
}
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-~+/=]{6,}", re.IGNORECASE)
_PROHIBITED_HOSTS = {"localhost", "localhost.localdomain", "metadata.google.internal"}


def is_prohibited_ip(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
    *,
    allow_loopback: bool = False,
) -> bool:
    """Return True if IP is private, loopback (unless allowed), link-local, reserved, unspecified, or multicast."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return is_prohibited_ip(ip.ipv4_mapped, allow_loopback=allow_loopback)
    if ip.is_link_local or ip.is_reserved or ip.is_unspecified or ip.is_multicast:
        return True
    if ip.is_loopback:
        return not allow_loopback
    return ip.is_private


def validate_url(
    url: str,
    *,
    allowed_hosts: tuple[str, ...] | list[str] = (),
    allow_private_networks: bool = False,
    allow_loopback: bool = False,
    resolve_dns: bool = True,
) -> list[str]:
    """Validate URL scheme, host allowlist, and resolved IP addresses against SSRF policy."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise SecurityError(f"Unsupported URL scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise SecurityError("Target URL missing hostname")

    if allowed_hosts and host not in allowed_hosts:
        raise SecurityError(f"Host '{host}' is not in configured allowed_hosts")

    low_host = host.casefold().rstrip(".")
    # Always reject cloud metadata hostname even when loopback is allowed.
    if not allow_private_networks:
        if low_host == "metadata.google.internal":
            raise SecurityError(f"Blocked cloud metadata hostname '{host}'.")
        is_localhost_name = low_host in {"localhost", "localhost.localdomain"} or low_host.endswith(
            ".localhost"
        )
        if is_localhost_name and not allow_loopback:
            raise SecurityError(
                f"Blocked local/metadata hostname '{host}'. "
                "Set allow_private_networks: true for local testing."
            )

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is not None:
        if not allow_private_networks and is_prohibited_ip(ip, allow_loopback=allow_loopback):
            raise SecurityError(
                f"Blocked private/metadata IP target '{host}'. "
                "Set allow_private_networks: true for local testing."
            )
        return [str(ip)]

    if not resolve_dns:
        return []

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addrinfos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise TargetError(f"Failed to resolve host '{host}': {exc}") from exc

    resolved_ips: list[str] = []
    for info in addrinfos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0]).split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if not allow_private_networks and is_prohibited_ip(
            resolved_ip, allow_loopback=allow_loopback
        ):
            raise SecurityError(
                f"Blocked host '{host}' resolving to prohibited IP '{ip_str}'. "
                "Set allow_private_networks: true for local testing."
            )
        if ip_str not in resolved_ips:
            resolved_ips.append(ip_str)
    return resolved_ips


class ValidatingHTTPTransport(httpx.HTTPTransport):
    """HTTP transport performing connect-time DNS validation and IP pinning against rebinding."""

    def __init__(
        self,
        *,
        allowed_hosts: tuple[str, ...] | list[str] = (),
        allow_private_networks: bool = False,
        allow_loopback: bool = False,
        verify: bool = True,
    ) -> None:
        super().__init__(verify=verify)
        self.allowed_hosts = list(allowed_hosts)
        self.allow_private_networks = allow_private_networks
        self.allow_loopback = allow_loopback

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        url_str = str(request.url)
        ips = validate_url(
            url_str,
            allowed_hosts=self.allowed_hosts,
            allow_private_networks=self.allow_private_networks,
            allow_loopback=self.allow_loopback,
            resolve_dns=True,
        )
        host = request.url.host
        try:
            ipaddress.ip_address(host)
            is_ip_literal = True
        except ValueError:
            is_ip_literal = False

        if not self.allow_private_networks and not is_ip_literal and ips:
            pinned_ip = ips[0]
            formatted_host = f"[{pinned_ip}]" if ":" in pinned_ip else pinned_ip
            netloc = request.url.netloc.decode("ascii")
            headers = request.headers.copy()
            if "host" not in {k.lower() for k in headers}:
                headers["Host"] = netloc
            extensions = dict(request.extensions)
            if request.url.scheme == "https" and "sni_hostname" not in extensions:
                extensions["sni_hostname"] = host
            pinned_url = request.url.copy_with(host=formatted_host)
            pinned_req = httpx.Request(
                method=request.method,
                url=pinned_url,
                headers=headers,
                stream=request.stream,
                extensions=extensions,
            )
            return super().handle_request(pinned_req)
        return super().handle_request(request)


class SecretRegistry:
    """Tracks literal secret values to scrub them from logs, error messages, and reports."""

    def __init__(self, initial_secrets: list[str] | None = None) -> None:
        self._secrets: set[str] = set()
        for val in initial_secrets or []:
            self.register_value(val)

    def register_value(self, value: str | None) -> None:
        if isinstance(value, str):
            stripped = value.strip()
            if len(stripped) >= 4:
                self._secrets.add(stripped)

    def register_env_vars(
        self, var_names: list[str] | set[str], env: dict[str, str] | None = None
    ) -> None:
        environ = os.environ if env is None else env
        for name in var_names:
            if name and name in environ:
                self.register_value(environ[name])

    @classmethod
    def from_config(cls, config: Any, env: dict[str, str] | None = None) -> SecretRegistry:
        """Build a registry from all credential env vars and sensitive headers in ContextProofConfig."""
        reg = cls()
        env_names: set[str] = set()
        if getattr(config, "model", None) is not None:
            env_names.add(config.model.api_key_env)
        if getattr(config, "hermes", None) is not None:
            env_names.add(config.hermes.api_key_env)
        app = getattr(config, "application", None)
        if app is not None:
            if app.auth_bearer_env:
                env_names.add(app.auth_bearer_env)
            for k, v in (app.headers or {}).items():
                if any(tok in k.lower() for tok in ("auth", "key", "token", "secret")):
                    reg.register_value(v)
                    if v.lower().startswith("bearer "):
                        reg.register_value(v[7:].strip())
        for prof in (getattr(config, "positional_profiles", None) or {}).values():
            env_names.add(prof.api_key_env)
        reg.register_env_vars(env_names, env=env)
        for env_name in env_names:
            kr_secret = load_credential("contextproof", f"model:{env_name}")
            if kr_secret:
                reg.register_value(kr_secret)
        return reg

    def scrub_text(self, text: str | None) -> str | None:
        if text is None:
            return None
        cleaned = _BEARER_RE.sub(r"\1***REDACTED***", text)
        for secret in sorted(self._secrets, key=len, reverse=True):
            if secret in cleaned:
                cleaned = cleaned.replace(secret, "***REDACTED***")
        return cleaned

    def scrub_obj(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: ("***REDACTED***" if k.lower() in _SECRET_KEYS else self.scrub_obj(v))
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [self.scrub_obj(x) for x in obj]
        if isinstance(obj, str):
            return self.scrub_text(obj)
        return obj


def store_credential(service: str, account: str, secret: str) -> bool:
    """Persist secret in OS keyring when available; return False if keyring backend unavailable."""
    try:
        import keyring

        keyring.set_password(service, account, secret)
        return True
    except Exception:
        return False


def load_credential(service: str, account: str) -> str | None:
    """Load secret from OS keyring when available; return None otherwise."""
    try:
        import keyring

        return keyring.get_password(service, account)
    except Exception:
        return None
