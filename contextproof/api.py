"""Loopback-only FastAPI control plane for the ContextProof operational UI."""

from __future__ import annotations

import json
import queue
import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from contextproof import service
from contextproof.errors import ContextProofError
from contextproof.execution.store import RunStore
from contextproof.models import VariantResult
from contextproof.security import store_credential
from contextproof.targets.hermes_discovery import (
    discover_local_targets,
    preview_hermes_env_enable,
)

UI_DIST_DIR = Path(__file__).resolve().parent / "ui_dist"


class PlanRequestBody(BaseModel):
    config_path: str
    profile: str | None = None


class StartRunBody(BaseModel):
    config_path: str
    profile: str | None = None
    baseline_path: str | None = None
    resume_failed: bool = False
    run_id: str | None = None


class SaveBaselineBody(BaseModel):
    config_path: str
    run_id: str | None = None
    name: str = "main"


class CredentialStoreBody(BaseModel):
    service_name: str = "contextproof"
    account: str
    secret: str


class _ActiveRunJob:
    def __init__(self, job_id: str, config_path: Path) -> None:
        self.job_id = job_id
        self.config_path = config_path
        self.run_id: str | None = None
        self.status: str = "starting"
        self.cancel_event = threading.Event()
        self.error: str | None = None
        self.verdict_dict: dict[str, Any] | None = None
        self.events: queue.Queue[dict[str, Any] | None] = queue.Queue(maxsize=1000)


class ControlPlaneState:
    """In-memory coordinator for supervised background evaluations and launch auth."""

    def __init__(self, default_config: Path | None = None, launch_token: str | None = None) -> None:
        self.default_config = default_config
        self.launch_token = launch_token or secrets.token_urlsafe(32)
        self.jobs: dict[str, _ActiveRunJob] = {}
        self.run_to_job: dict[str, _ActiveRunJob] = {}
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cp-api-run")
        self._discover_cache: tuple[float, list[Any]] | None = None
        self._output_dir_cache: dict[str, tuple[int, Path]] = {}

    def resolve_output_dir(self, config_path: Path | None = None) -> Path:
        cfg_file = config_path or self.default_config
        if cfg_file and cfg_file.exists():
            key = str(cfg_file.resolve())
            mtime = cfg_file.stat().st_mtime_ns
            cached = self._output_dir_cache.get(key)
            if cached and cached[0] == mtime:
                return cached[1]
            prep = service.load_and_prepare(cfg_file, strict_env=False)
            out_dir = prep.base_dir / prep.config.report.output_dir
            self._output_dir_cache[key] = (mtime, out_dir)
            return out_dir
        return Path.cwd() / "artifacts"

    def shutdown(self) -> None:
        with self._lock:
            for job in self.jobs.values():
                job.cancel_event.set()
        self._executor.shutdown(wait=False)


def _is_allowed_loopback_origin(origin: str) -> bool:
    parsed = urlparse(origin)
    if parsed.scheme not in {"http", "https"}:
        return False
    return (parsed.hostname or "").lower() in {"127.0.0.1", "localhost", "::1"}


def _is_allowed_host(host_header: str) -> bool:
    host_only = host_header.split(":", 1)[0].strip("[]").lower()
    return host_only in {"127.0.0.1", "localhost", "::1", "testserver"}


def create_app(
    *,
    default_config: Path | None = None,
    launch_token: str | None = None,
) -> FastAPI:
    """Build hardened loopback FastAPI app sharing headless service.py logic."""
    state = ControlPlaneState(default_config=default_config, launch_token=launch_token)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        out_dir = state.resolve_output_dir()
        if (out_dir / "contextproof.db").exists():
            RunStore(out_dir).mark_interrupted_stale_runs()
        try:
            yield
        finally:
            state.shutdown()

    api = FastAPI(title="ContextProof Local Control Plane", version="2.0", lifespan=lifespan)
    api.state.cp = state

    @api.middleware("http")
    async def _loopback_security_guard(request: Request, call_next):
        host_hdr = request.headers.get("host", "")
        if host_hdr and not _is_allowed_host(host_hdr):
            return JSONResponse({"detail": "Forbidden Host header"}, status_code=403)

        origin = request.headers.get("origin")
        if origin and not _is_allowed_loopback_origin(origin):
            return JSONResponse({"detail": "Cross-origin browser access blocked"}, status_code=403)

        path = request.url.path
        if path.startswith("/api/") and path != "/api/health":
            auth = request.headers.get("authorization", "")
            hdr_tok = request.headers.get("x-contextproof-token", "")
            q_tok = request.query_params.get("token", "") if path.endswith("/events") else ""
            bearer = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
            supplied = bearer or hdr_tok or q_tok
            if not secrets.compare_digest(supplied, state.launch_token):
                return JSONResponse({"detail": "Unauthorized local API request"}, status_code=401)
        return await call_next(request)

    @api.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "default_config": str(state.default_config) if state.default_config else None,
            "ui_bundled": UI_DIST_DIR.is_dir(),
        }

    @api.get("/api/targets/discover")
    def discover_targets(response: Response, refresh: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with state._lock:
            cached = state._discover_cache
            if not refresh and cached and (now - cached[0]) < 5.0:
                items = cached[1]
            else:
                items = discover_local_targets()
                state._discover_cache = (now, items)
        response.headers["Cache-Control"] = "private, max-age=5"
        return {
            "targets": [
                {
                    "kind": t.kind,
                    "url": t.url,
                    "status": t.status,
                    "auth_required": t.auth_required,
                    "models": t.models,
                    "notes": t.notes,
                }
                for t in items
            ]
        }

    @api.get("/api/targets/hermes/preview")
    def hermes_preview(port: int = 8642) -> dict[str, str]:
        sample = "cp_hermes_" + secrets.token_urlsafe(12)
        return {"env_snippet": preview_hermes_env_enable(sample, port=port)}

    @api.post("/api/credentials")
    def save_credential(body: CredentialStoreBody) -> dict[str, Any]:
        saved = store_credential(body.service_name, body.account, body.secret)
        return {"stored_in_keyring": saved, "account": body.account}

    @api.post("/api/plan")
    def create_plan(body: PlanRequestBody) -> dict[str, Any]:
        try:
            prep, run_plan = service.plan_project(Path(body.config_path), profile=body.profile)
        except ContextProofError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        cli_cmd = f"contextproof run --config {body.config_path}"
        if body.profile:
            cli_cmd += f" --profile {body.profile}"
        return {
            "plan": run_plan.model_dump(),
            "execution_mode": run_plan.variants[0].execution_mode.value if run_plan.variants else "context_stress",
            "warnings": prep.warnings,
            "cli_command": cli_cmd,
        }

    @api.get("/api/runs")
    def list_runs(config_path: str | None = None, limit: int = 50) -> dict[str, Any]:
        out_dir = state.resolve_output_dir(Path(config_path) if config_path else None)
        if not (out_dir / "contextproof.db").exists():
            return {"runs": []}
        store = RunStore(out_dir)
        return {"runs": store.list_runs(limit=limit)}

    @api.post("/api/runs")
    def start_run(body: StartRunBody) -> dict[str, Any]:
        cfg_path = Path(body.config_path)
        if not cfg_path.exists():
            raise HTTPException(status_code=404, detail=f"Config not found: {cfg_path}")

        job_id = f"job-{uuid.uuid4().hex[:10]}"
        job = _ActiveRunJob(job_id, cfg_path)
        with state._lock:
            state.jobs[job_id] = job

        def _worker() -> None:
            def _on_start(manifest, run_plan, skipped: int, pending: int) -> None:
                job.run_id = manifest.run_id
                job.status = "running"
                with state._lock:
                    state.run_to_job[manifest.run_id] = job
                with _suppress_full():
                    job.events.put_nowait(
                        {
                            "event": "run.started",
                            "run_id": manifest.run_id,
                            "total_requests": run_plan.total_requests,
                            "skipped": skipped,
                            "pending": pending,
                        }
                    )

            def _on_progress(res: VariantResult) -> None:
                with _suppress_full():
                    job.events.put_nowait(
                        {
                            "event": "variant.completed",
                            "variant_key": res.variant_key,
                            "case_id": res.case_id,
                            "passed": res.answer_grade.passed if res.answer_grade else None,
                            "execution_error": res.execution_error,
                            "latency_ms": res.latency_ms,
                        }
                    )

            try:
                exec_res = service.run_project(
                    cfg_path,
                    profile=body.profile,
                    baseline=Path(body.baseline_path) if body.baseline_path else None,
                    resume_failed=body.resume_failed,
                    run_id=body.run_id,
                    cancel_event=job.cancel_event,
                    on_progress=_on_progress,
                    on_run_started=_on_start,
                )
                job.run_id = exec_res.manifest.run_id
                job.status = exec_res.manifest.status.value
                job.verdict_dict = exec_res.verdict.model_dump()
                with _suppress_full():
                    job.events.put_nowait(
                        {
                            "event": "run.finished",
                            "run_id": exec_res.manifest.run_id,
                            "status": job.status,
                            "verdict": job.verdict_dict,
                        }
                    )
            except Exception as exc:
                job.status = "failed"
                job.error = str(exc)
                with _suppress_full():
                    job.events.put_nowait({"event": "run.error", "error": str(exc)})
            finally:
                with _suppress_full():
                    job.events.put_nowait(None)

        state._executor.submit(_worker)
        return {"job_id": job_id, "status": "accepted"}

    @api.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        job = state.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return {
            "job_id": job.job_id,
            "run_id": job.run_id,
            "status": job.status,
            "error": job.error,
            "verdict": job.verdict_dict,
        }

    @api.get("/api/runs/{run_id}")
    def get_run(run_id: str, response: Response, config_path: str | None = None) -> dict[str, Any]:
        out_dir = state.resolve_output_dir(Path(config_path) if config_path else None)
        store = RunStore(out_dir)
        try:
            manifest, run_plan, results = store.load_run(run_id)
        except ContextProofError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if manifest.status.value in {"completed", "failed", "interrupted"}:
            response.headers["Cache-Control"] = "private, max-age=30"
        rdir = store.run_dir(manifest.run_id)
        summary = {}
        for fname, key in (("metrics.json", "metrics"), ("verdict.json", "verdict"), ("comparison.json", "comparison")):
            fpath = rdir / fname
            if fpath.exists():
                summary[key] = json.loads(fpath.read_text(encoding="utf-8"))
        return {
            "manifest": manifest.model_dump(),
            "plan": run_plan.model_dump(),
            "results": [r.model_dump() for r in results],
            **summary,
        }

    @api.post("/api/runs/{run_id}/stop")
    def stop_run(run_id: str) -> dict[str, str]:
        with state._lock:
            job = state.run_to_job.get(run_id) or state.jobs.get(run_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Active run job not found")
        job.cancel_event.set()
        job.status = "stopping"
        return {"run_id": run_id, "status": "stopping"}

    @api.get("/api/jobs/{job_id}/events")
    def stream_job_events(job_id: str) -> StreamingResponse:
        job = state.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")

        def _gen():
            while True:
                try:
                    ev = job.events.get(timeout=10.0)
                except queue.Empty:
                    yield ": keepalive\n\n"
                    continue
                if ev is None:
                    yield "event: done\ndata: {}\n\n"
                    break
                yield f"event: {ev.get('event', 'message')}\ndata: {json.dumps(ev)}\n\n"

        return StreamingResponse(_gen(), media_type="text/event-stream")

    @api.post("/api/baselines/save")
    def save_baseline(body: SaveBaselineBody) -> dict[str, str]:
        try:
            out_path = service.save_baseline_from_run(
                Path(body.config_path), name=body.name, run_id=body.run_id
            )
            return {"baseline_path": str(out_path)}
        except ContextProofError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if (UI_DIST_DIR / "assets").is_dir():
        api.mount("/assets", StaticFiles(directory=str(UI_DIST_DIR / "assets")), name="ui-assets")

    @api.get("/")
    def ui_index():
        idx = UI_DIST_DIR / "index.html"
        if idx.exists():
            return FileResponse(idx)
        return JSONResponse({"service": "ContextProof API", "ui_bundled": False})

    return api


class _suppress_full:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, _exc, _tb):
        return exc_type is queue.Full


def launch_local_ui(
    *,
    config_path: Path | None = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    """Start local FastAPI + SPA server on loopback and optionally open system browser."""
    import webbrowser

    import uvicorn

    token = secrets.token_urlsafe(24)
    application = create_app(default_config=config_path, launch_token=token)
    url = f"http://{host}:{port}/#token={token}"
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    uvicorn.run(application, host=host, port=port, log_level="warning")


__all__ = ["ControlPlaneState", "UI_DIST_DIR", "create_app", "launch_local_ui"]
