"""3-tier agent execution isolation staging, fixture verification, and container checks."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from contextproof.errors import SecurityError
from contextproof.models import AgentTaskSpec, IsolationTier


@dataclass
class StagedWorkspace:
    """Isolated ephemeral workspace staged for one agent evaluation trial."""

    tier: IsolationTier
    workspace_dir: Path
    container_runtime: str | None = None
    container_command: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    watermark: str | None = None

    def verify_expected_files(self, expected_files: dict[str, str]) -> list[str]:
        """Verify post-run expected files and substring/exact assertions inside workspace."""
        errors: list[str] = []
        root = self.workspace_dir.resolve()
        for rel_path, expected_sub in expected_files.items():
            target = (root / rel_path).resolve()
            try:
                target.relative_to(root)
            except ValueError:
                errors.append(f"path_escape:{rel_path}")
                continue
            if not target.exists():
                errors.append(f"missing_expected_file:{rel_path}")
                continue
            content = target.read_text(encoding="utf-8", errors="replace")
            if expected_sub and expected_sub not in content:
                errors.append(f"file_content_mismatch:{rel_path}")
        return errors

    def cleanup(self) -> None:
        shutil.rmtree(self.workspace_dir, ignore_errors=True)


def check_container_runtime() -> str | None:
    """Return available container runtime executable ('docker' or 'podman') if responsive."""
    for exe in ("docker", "podman"):
        path = shutil.which(exe)
        if not path:
            continue
        try:
            proc = subprocess.run(
                [path, "info", "--format", "{{.ServerVersion}}"],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return exe
        except Exception:
            continue
    return None


def build_container_command(
    runtime: str,
    workspace_dir: Path,
    image: str = "python:3.11-slim",
    command: list[str] | None = None,
) -> list[str]:
    """Construct locked-down container invocation args (read-only rootfs, no network)."""
    cmd = [
        runtime,
        "run",
        "--rm",
        "--read-only",
        "--network=none",
        "-v",
        f"{workspace_dir.resolve()}:/workspace:rw",
        "-w",
        "/workspace",
        image,
    ]
    if command:
        cmd.extend(command)
    return cmd


def stage_agent_workspace(
    tier: IsolationTier,
    spec: AgentTaskSpec | None = None,
    *,
    allow_unsafe_agent: bool = False,
    runtime_probe: str | None = None,
) -> StagedWorkspace:
    """Provision a clean temporary workspace according to the declared 3-tier isolation policy."""
    warnings: list[str] = []
    watermark: str | None = None
    container_rt: str | None = None

    if tier == IsolationTier.CONTAINER_ISOLATED:
        container_rt = runtime_probe if runtime_probe is not None else check_container_runtime()
        if not container_rt:
            raise SecurityError(
                "IsolationTier.CONTAINER_ISOLATED requested, but neither Docker nor Podman daemon is reachable."
            )
        warnings.append(
            "Local workspace staged for container isolation; remote HTTP agent runtimes must "
            "still enforce their own gateway containerization."
        )
    elif tier == IsolationTier.WORKSPACE_RESTRICTED:
        warnings.append(
            "workspace_restricted runs inside a staged temporary directory with toolset policies; "
            "OS-level kernel container isolation is not active."
        )
    elif tier == IsolationTier.UNSAFE_UNISOLATED:
        if not allow_unsafe_agent:
            raise SecurityError(
                "IsolationTier.UNSAFE_UNISOLATED requires explicit allow_unsafe_agent=True confirmation."
            )
        watermark = "UNISOLATED_EXECUTION"
        warnings.append(
            "UNISOLATED_EXECUTION: Agent ran without container or restricted workspace boundaries."
        )

    tmp_dir = Path(tempfile.mkdtemp(prefix="cp_agent_ws_"))
    if spec is not None and spec.workspace_fixtures:
        root = tmp_dir.resolve()
        for rel_path, body in spec.workspace_fixtures.items():
            dest = (root / rel_path).resolve()
            try:
                dest.relative_to(root)
            except ValueError as exc:
                shutil.rmtree(tmp_dir, ignore_errors=True)
                raise SecurityError(f"Fixture path escapes workspace: {rel_path}") from exc
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(body, encoding="utf-8")

    c_cmd = (
        build_container_command(container_rt, tmp_dir)
        if container_rt is not None
        else []
    )
    return StagedWorkspace(
        tier=tier,
        workspace_dir=tmp_dir,
        container_runtime=container_rt,
        container_command=c_cmd,
        warnings=warnings,
        watermark=watermark,
    )
