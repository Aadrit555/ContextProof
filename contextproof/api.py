"""Local HTTP JSON API exposing the ContextProof Python engine to the frontend."""

from __future__ import annotations

import json
import mimetypes
import os
import sqlite3
import uuid
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx

from contextproof import GRADER_VERSION, SCHEMA_VERSION, __version__
from contextproof.comparison.baseline import load_baseline, save_baseline
from contextproof.comparison.paired import calculate_deltas
from contextproof.config import (
    ContextProofConfig,
    hash_config,
    load_config,
    resolve_env_refs,
    validate_config,
)
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.errors import ContextProofError
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import (
    AggregatedMetrics,
    ComparisonSummary,
    FillerProfile,
    RunManifest,
    RunStatus,
    Verdict,
)
from contextproof.planning import build_run_plan
from contextproof.reporting.html_report import write_html_report
from contextproof.reporting.json_report import write_json_report
from contextproof.reporting.junit import write_junit_report
from contextproof.suite import hash_suite, load_suite, validate_suite
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget
from contextproof.tokenization import load_tokenizer


class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str = "API_ERROR") -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


class ContextProofService:
    """Stateless-per-request service wrapper around ContextProof domain modules."""

    def __init__(
        self,
        config_path: str | Path,
        *,
        frontend_dist: str | Path | None = None,
    ) -> None:
        self.config_path = Path(config_path).resolve()
        self.base_dir = self.config_path.parent
        self.frontend_dist = Path(frontend_dist).resolve() if frontend_dist else None

    def _load(self, *, strict_env: bool = False) -> tuple[ContextProofConfig, list[str], dict, list]:
        cfg = load_config(self.config_path)
        cfg, unresolved = resolve_env_refs(cfg, strict=False)
        warnings = validate_config(cfg, base_dir=self.base_dir, require_resolved_model=strict_env)
        corpus = load_source_manifest(self.base_dir / cfg.suite.corpus_dir)
        cases = load_suite(self.base_dir / cfg.suite.path)
        validate_suite(cases, corpus)
        return cfg, unresolved + warnings, corpus, cases

    def _store(self, cfg: ContextProofConfig) -> RunStore:
        return RunStore(self.base_dir / cfg.report.output_dir)

    def _baselines_dir(self, cfg: ContextProofConfig) -> Path:
        if cfg.comparison.baseline_path:
            return (self.base_dir / cfg.comparison.baseline_path).parent
        return self.base_dir / "baselines"

    def health(self) -> dict[str, Any]:
        cfg, warnings, corpus, cases = self._load(strict_env=False)
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        ident = tok.tokenizer_identity()
        return {
            "status": "ok",
            "version": __version__,
            "grader_version": GRADER_VERSION,
            "schema_version": SCHEMA_VERSION,
            "project": cfg.project.model_dump(),
            "config_path": str(self.config_path),
            "suite_count": len(cases),
            "corpus_count": len(corpus),
            "tokenizer": ident.model_dump(),
            "api_key_env": cfg.model.api_key_env,
            "api_key_set": bool(os.environ.get(cfg.model.api_key_env)),
            "warnings": warnings,
        }

    def list_runs(self) -> dict[str, Any]:
        cfg, _, _, _ = self._load(strict_env=False)
        store = self._store(cfg)
        runs: list[dict[str, Any]] = []
        if store.db_path.exists():
            with sqlite3.connect(store.db_path) as conn:
                rows = conn.execute(
                    "SELECT run_id, created_at, completed_at, status, model_id, run_dir "
                    "FROM runs ORDER BY created_at DESC"
                ).fetchall()
        else:
            rows = []

        for run_id, created_at, completed_at, status, model_id, run_dir_str in rows:
            rdir = Path(run_dir_str)
            verdict_data: dict[str, Any] | None = None
            metrics_data: dict[str, Any] | None = None
            comp_data: dict[str, Any] | None = None
            if (rdir / "verdict.json").exists():
                verdict_data = json.loads((rdir / "verdict.json").read_text(encoding="utf-8"))
            if (rdir / "metrics.json").exists():
                metrics_data = json.loads((rdir / "metrics.json").read_text(encoding="utf-8"))
            if (rdir / "comparison.json").exists():
                comp_data = json.loads((rdir / "comparison.json").read_text(encoding="utf-8"))

            runs.append(
                {
                    "run_id": run_id,
                    "created_at": created_at,
                    "completed_at": completed_at,
                    "status": status,
                    "model_id": model_id,
                    "verdict": verdict_data.get("status") if verdict_data else None,
                    "exit_code": verdict_data.get("exit_code") if verdict_data else None,
                    "coverage_ratio": metrics_data.get("coverage_ratio") if metrics_data else None,
                    "total_planned": metrics_data.get("total_planned") if metrics_data else None,
                    "total_completed": metrics_data.get("total_completed") if metrics_data else None,
                    "total_errors": metrics_data.get("total_errors") if metrics_data else None,
                    "answer_accuracy": (
                        metrics_data.get("answer_accuracy", {}).get("value")
                        if metrics_data
                        else None
                    ),
                    "regressions_count": (
                        len(comp_data.get("regressions", [])) if comp_data else 0
                    ),
                    "critical_regressions_count": (
                        len(comp_data.get("critical_regressions", [])) if comp_data else 0
                    ),
                }
            )
        return {"runs": runs}

    def get_run(self, run_id: str) -> dict[str, Any]:
        cfg, _, _, _ = self._load(strict_env=False)
        store = self._store(cfg)
        manifest, plan_obj, results = store.load_run(run_id)
        rdir = store.run_dir(manifest.run_id)
        attempts = store.load_attempts(manifest.run_id)

        if (rdir / "metrics.json").exists():
            metrics = AggregatedMetrics.model_validate_json(
                (rdir / "metrics.json").read_text(encoding="utf-8")
            )
        else:
            metrics = aggregate_metrics(
                results,
                plan_obj.total_requests,
                pricing=cfg.pricing,
                model_context_limit=plan_obj.model_context_limit,
            )

        comparison: ComparisonSummary | None = None
        if (rdir / "comparison.json").exists():
            comparison = ComparisonSummary.model_validate_json(
                (rdir / "comparison.json").read_text(encoding="utf-8")
            )

        verdict: Verdict
        if (rdir / "verdict.json").exists():
            verdict = Verdict.model_validate_json(
                (rdir / "verdict.json").read_text(encoding="utf-8")
            )
        else:
            verdict = evaluate_policy(metrics, comparison, cfg.gate)

        return {
            "manifest": manifest.model_dump(mode="json"),
            "plan": plan_obj.model_dump(mode="json"),
            "metrics": metrics.model_dump(mode="json"),
            "comparison": comparison.model_dump(mode="json") if comparison else None,
            "verdict": verdict.model_dump(mode="json"),
            "results": [r.model_dump(mode="json") for r in results],
            "attempts": [a.model_dump(mode="json") for a in attempts],
            "artifacts": {
                name: (rdir / name).exists()
                for name in (
                    "manifest.json",
                    "plan.json",
                    "attempts.jsonl",
                    "results.jsonl",
                    "metrics.json",
                    "comparison.json",
                    "verdict.json",
                    "summary.json",
                    "report.html",
                    "junit.xml",
                )
            },
        }

    def _apply_plan_overrides(
        self, cfg: ContextProofConfig, body: dict[str, Any]
    ) -> ContextProofConfig:
        updated = cfg.model_copy(deep=True)
        if "context_limit" in body and body["context_limit"] is not None:
            updated.model.context_limit = int(body["context_limit"])
        if "token_safety_margin" in body and body["token_safety_margin"] is not None:
            updated.model.token_safety_margin = float(body["token_safety_margin"])
        if "max_retries" in body and body["max_retries"] is not None:
            updated.model.max_retries = int(body["max_retries"])
        if "max_cases" in body and body["max_cases"] is not None:
            updated.experiment.max_cases = int(body["max_cases"])
        if "lengths" in body and body["lengths"]:
            updated.experiment.lengths = [float(x) for x in body["lengths"]]
        if "positions" in body and body["positions"]:
            updated.experiment.positions = [float(x) for x in body["positions"]]
        if "fillers" in body and body["fillers"]:
            updated.experiment.fillers = [FillerProfile(str(x)) for x in body["fillers"]]
        if "model" in body and body["model"]:
            updated.model.model = str(body["model"])
        if "base_url" in body and body["base_url"]:
            updated.model.base_url = str(body["base_url"])
        # Re-run Pydantic validation bounds
        return ContextProofConfig.model_validate(updated.model_dump(by_alias=True))

    def plan_run(self, body: dict[str, Any]) -> dict[str, Any]:
        cfg, warnings, corpus, cases = self._load(strict_env=False)
        cfg = self._apply_plan_overrides(cfg, body)
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        profile = body.get("profile")
        run_plan = build_run_plan(
            cfg,
            cases,
            corpus,
            tok.tokenizer_identity(),
            profile_override=str(profile) if profile else None,
            tokenizer=tok,
        )
        return {
            "plan": run_plan.model_dump(mode="json"),
            "warnings": warnings + run_plan.preflight_warnings,
        }

    def execute_run(self, body: dict[str, Any]) -> dict[str, Any]:
        cfg = load_config(self.config_path)
        cfg = self._apply_plan_overrides(cfg, body)
        cfg, unresolved = resolve_env_refs(cfg, strict=False)
        warnings = validate_config(cfg, base_dir=self.base_dir, require_resolved_model=True)
        corpus = load_source_manifest(self.base_dir / cfg.suite.corpus_dir)
        cases = load_suite(self.base_dir / cfg.suite.path)
        validate_suite(cases, corpus)

        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        profile = body.get("profile")
        run_plan = build_run_plan(
            cfg,
            cases,
            corpus,
            tok.tokenizer_identity(),
            profile_override=str(profile) if profile else None,
            tokenizer=tok,
        )
        if run_plan.min_remaining_capacity_tokens < 0:
            raise ApiError(
                HTTPStatus.BAD_REQUEST,
                run_plan.preflight_warnings[0]
                if run_plan.preflight_warnings
                else "Effective input tokens exceed context_limit",
                code="CONTEXT_BUDGET_EXCEEDED",
            )

        if cfg.application.enabled:
            target = HttpApplicationTarget(cfg.application, base_dir=self.base_dir)
            target_mode = "application"
        else:
            target = OpenAICompatibleTarget(cfg.model)
            target_mode = "reader"

        run_id = f"run-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        manifest = RunManifest(
            run_id=run_id,
            schema_version=SCHEMA_VERSION,
            grader_version=GRADER_VERSION,
            created_at=datetime.now(UTC).isoformat(),
            status=RunStatus.RUNNING,
            config_hash=hash_config(cfg),
            suite_hash=hash_suite(cases),
            corpus_hash=hash_sources(corpus),
            model_id=cfg.model.model,
            model_revision=cfg.model.model_revision,
            tokenizer=tok.tokenizer_identity(),
            context_limit=cfg.model.context_limit,
            endpoint_identity=target.endpoint_identity(),
            generation_params=cfg.model.generation.model_dump(),
            target_mode=target_mode,
        )
        store = self._store(cfg)
        rdir = store.create_run(manifest, run_plan)
        cases_by_id = {c.case_id: c for c in cases}

        try:
            results = execute_plan(
                plan=run_plan,
                manifest=manifest,
                cases_by_id=cases_by_id,
                corpus=corpus,
                tokenizer=tok,
                target=target,
                store=store,
                seed=cfg.experiment.seed,
                max_tokens=cfg.model.generation.max_tokens,
                temperature=cfg.model.generation.temperature,
                top_p=cfg.model.generation.top_p,
                redact_raw_responses=cfg.report.redact_raw_responses,
                token_safety_margin=cfg.model.token_safety_margin,
                max_retries=cfg.model.max_retries,
                allow_post_retry=cfg.application.allow_post_retry,
                has_idempotency_key=bool(cfg.application.idempotency_key_header),
            )
        finally:
            target.close()

        return self._finalize_and_return(
            cfg,
            store,
            rdir,
            manifest,
            run_plan,
            results,
            cases_by_id,
            warnings + unresolved + run_plan.preflight_warnings,
            baseline_override=body.get("baseline"),
        )

    def resume_run(self, run_id: str) -> dict[str, Any]:
        cfg, warnings, corpus, cases = self._load(strict_env=True)
        store = self._store(cfg)
        manifest, run_plan, existing_results = store.load_run(run_id)
        target_mode = "application" if cfg.application.enabled else "reader"

        if manifest.target_mode != target_mode:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Resume incompatible: target_mode mismatch")
        if manifest.suite_hash != hash_suite(cases):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Resume incompatible: suite hash mismatch")
        if manifest.corpus_hash != hash_sources(corpus):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Resume incompatible: corpus hash mismatch")
        if manifest.config_hash != hash_config(cfg):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Resume incompatible: config hash mismatch")

        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        attempts = store.load_attempts(manifest.run_id)
        offsets: dict[str, int] = {}
        for att in attempts:
            offsets[att.variant_key] = max(offsets.get(att.variant_key, 0), att.attempt_number)

        store.mark_running(manifest)
        if cfg.application.enabled:
            target = HttpApplicationTarget(cfg.application, base_dir=self.base_dir)
        else:
            target = OpenAICompatibleTarget(cfg.model)

        cases_by_id = {c.case_id: c for c in cases}
        try:
            results = execute_plan(
                plan=run_plan,
                manifest=manifest,
                cases_by_id=cases_by_id,
                corpus=corpus,
                tokenizer=tok,
                target=target,
                store=store,
                seed=cfg.experiment.seed,
                max_tokens=cfg.model.generation.max_tokens,
                temperature=cfg.model.generation.temperature,
                top_p=cfg.model.generation.top_p,
                redact_raw_responses=cfg.report.redact_raw_responses,
                token_safety_margin=cfg.model.token_safety_margin,
                max_retries=cfg.model.max_retries,
                allow_post_retry=cfg.application.allow_post_retry,
                has_idempotency_key=bool(cfg.application.idempotency_key_header),
                existing_results=existing_results,
                initial_attempt_offsets=offsets,
            )
        finally:
            target.close()

        return self._finalize_and_return(
            cfg,
            store,
            store.run_dir(manifest.run_id),
            manifest,
            run_plan,
            results,
            cases_by_id,
            warnings,
        )

    def _finalize_and_return(
        self,
        cfg: ContextProofConfig,
        store: RunStore,
        rdir: Path,
        manifest: RunManifest,
        run_plan: Any,
        results: list[Any],
        cases_by_id: dict[str, Any],
        warnings: list[str],
        baseline_override: str | None = None,
    ) -> dict[str, Any]:
        grade_results(results, cases_by_id)
        store.write_results_atomic(manifest.run_id, results)
        metrics = aggregate_metrics(
            results,
            run_plan.total_requests,
            pricing=cfg.pricing,
            model_context_limit=run_plan.model_context_limit,
        )
        baseline_path: Path | None = None
        if baseline_override:
            baseline_path = self._baselines_dir(cfg) / f"{baseline_override}.json"
        elif cfg.comparison.baseline_path:
            baseline_path = self.base_dir / cfg.comparison.baseline_path

        comparison = None
        baseline_expected = baseline_path is not None
        if baseline_path is not None and baseline_path.exists():
            base_art = load_baseline(baseline_path)
            comparison = calculate_deltas(
                base_art,
                manifest,
                metrics,
                results,
                expected_changes=cfg.comparison.expected_changes,
            )

        verdict = evaluate_policy(
            metrics, comparison, cfg.gate, baseline_expected=baseline_expected
        )
        final_status = RunStatus.FAILED if verdict.exit_code == 3 else RunStatus.COMPLETED
        store.finalize_run(
            manifest, final_status, metrics=metrics, comparison=comparison, verdict=verdict
        )
        if cfg.report.json_report:
            write_json_report(
                rdir / "summary.json", manifest, metrics, verdict, results, comparison
            )
        if cfg.report.html:
            write_html_report(
                rdir / "report.html",
                manifest,
                run_plan,
                metrics,
                verdict,
                results,
                comparison,
                warnings=warnings,
            )
        if cfg.report.junit:
            write_junit_report(rdir / "junit.xml", manifest, results, verdict)
        return self.get_run(manifest.run_id)

    def get_suites(self) -> dict[str, Any]:
        cfg, _, corpus, cases = self._load(strict_env=False)
        return {
            "suite_path": str(self.base_dir / cfg.suite.path),
            "corpus_dir": str(self.base_dir / cfg.suite.corpus_dir),
            "suite_hash": hash_suite(cases),
            "corpus_hash": hash_sources(corpus),
            "cases": [c.model_dump(mode="json") for c in cases],
            "sources": [corpus[k].model_dump(mode="json") for k in sorted(corpus)],
        }

    def list_baselines(self) -> dict[str, Any]:
        cfg, _, _, _ = self._load(strict_env=False)
        bdir = self._baselines_dir(cfg)
        items: list[dict[str, Any]] = []
        if bdir.exists():
            for p in sorted(bdir.glob("*.json")):
                art = load_baseline(p)
                items.append(
                    {
                        "name": p.stem,
                        "path": str(p),
                        "manifest": art.manifest.model_dump(mode="json"),
                        "metrics": art.metrics.model_dump(mode="json"),
                        "results_count": len(art.results),
                    }
                )
        return {
            "baselines_dir": str(bdir),
            "configured_baseline_path": cfg.comparison.baseline_path,
            "baselines": items,
        }

    def create_baseline(self, body: dict[str, Any]) -> dict[str, Any]:
        cfg, _, _, _ = self._load(strict_env=False)
        store = self._store(cfg)
        name = str(body.get("name") or "main").strip()
        if not name or "/" in name or "\\" in name or ".." in name:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid baseline name")
        run_id = body.get("run_id")
        target_ref: str | Path = run_id if run_id else (store.output_dir / "latest.json")
        manifest, plan_obj, results = store.load_run(target_ref)
        metrics = aggregate_metrics(
            results,
            plan_obj.total_requests,
            pricing=cfg.pricing,
            model_context_limit=plan_obj.model_context_limit,
        )
        out_path = self._baselines_dir(cfg) / f"{name}.json"
        save_baseline(out_path, manifest, metrics, results)
        return {"name": name, "path": str(out_path), "run_id": manifest.run_id}

    def compare_runs(self, body: dict[str, Any]) -> dict[str, Any]:
        cfg, _, _, _ = self._load(strict_env=False)
        store = self._store(cfg)
        baseline_name = str(body.get("baseline") or "main")
        run_id = str(body.get("run_id") or "")
        if not run_id:
            raise ApiError(HTTPStatus.BAD_REQUEST, "run_id is required")
        bpath = self._baselines_dir(cfg) / f"{baseline_name}.json"
        base_art = load_baseline(bpath)
        cand_manifest, cand_plan, cand_results = store.load_run(run_id)
        cand_metrics = aggregate_metrics(
            cand_results,
            cand_plan.total_requests,
            pricing=cfg.pricing,
            model_context_limit=cand_plan.model_context_limit,
        )
        comp = calculate_deltas(
            base_art,
            cand_manifest,
            cand_metrics,
            cand_results,
            expected_changes=cfg.comparison.expected_changes,
        )
        verdict = evaluate_policy(cand_metrics, comp, cfg.gate, baseline_expected=True)
        return {
            "comparison": comp.model_dump(mode="json"),
            "verdict": verdict.model_dump(mode="json"),
        }

    def get_targets(self) -> dict[str, Any]:
        cfg, warnings, _, _ = self._load(strict_env=False)
        return {
            "model": cfg.model.model_dump(mode="json"),
            "api_key_set": bool(os.environ.get(cfg.model.api_key_env)),
            "application": cfg.application.model_dump(mode="json"),
            "positional_profiles": {
                k: v.model_dump(mode="json") for k, v in cfg.positional_profiles.items()
            },
            "warnings": warnings,
        }

    def validate_targets(self, body: dict[str, Any]) -> dict[str, Any]:
        cfg, warnings, corpus, cases = self._load(strict_env=False)
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        ident = tok.tokenizer_identity()
        probe_status: dict[str, Any] | None = None
        if body.get("probe"):
            cfg_strict, _, _, _ = self._load(strict_env=True)
            url = cfg_strict.model.base_url.rstrip("/") + "/models"
            headers: dict[str, str] = {}
            key = os.environ.get(cfg_strict.model.api_key_env, "")
            if key:
                headers["Authorization"] = f"Bearer {key}"
            try:
                resp = httpx.get(
                    url, headers=headers, timeout=8.0, verify=cfg_strict.model.verify_tls
                )
                probe_status = {"url": url, "status_code": resp.status_code, "ok": resp.status_code < 400}
            except httpx.HTTPError as exc:
                probe_status = {"url": url, "status_code": None, "ok": False, "error": str(exc)}
        return {
            "valid": True,
            "cases": len(cases),
            "sources": len(corpus),
            "tokenizer": ident.model_dump(mode="json"),
            "api_key_set": bool(os.environ.get(cfg.model.api_key_env)),
            "warnings": warnings,
            "probe": probe_status,
        }

    def get_settings(self) -> dict[str, Any]:
        cfg, warnings, _, _ = self._load(strict_env=False)
        return {
            "config_path": str(self.config_path),
            "config_dir": str(self.base_dir),
            "resolved_output_dir": str(self.base_dir / cfg.report.output_dir),
            "resolved_baselines_dir": str(self._baselines_dir(cfg)),
            "config": cfg.model_dump(by_alias=True, mode="json"),
            "warnings": warnings,
        }


def make_handler(service: ContextProofService) -> type[BaseHTTPRequestHandler]:
    """Create a thread-safe HTTP handler bound to ContextProofService."""

    class ContextProofHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: Any) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            if length > 1_048_576:
                raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request body too large")
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except ValueError as exc:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Invalid JSON body: {exc}") from exc
            if not isinstance(parsed, dict):
                raise ApiError(HTTPStatus.BAD_REQUEST, "JSON body must be an object")
            return parsed

        def _serve_static(self, path: str) -> bool:
            dist = service.frontend_dist
            if not dist or not dist.exists():
                return False
            rel = path.lstrip("/") or "index.html"
            target = (dist / rel).resolve()
            if not str(target).startswith(str(dist)) or not target.is_file():
                target = dist / "index.html"
            if not target.is_file():
                return False
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return True

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            path = unquote(urlparse(self.path).path)
            try:
                if path == "/api/health":
                    self._send_json(200, service.health())
                elif path == "/api/runs":
                    self._send_json(200, service.list_runs())
                elif path.startswith("/api/runs/"):
                    run_id = path[len("/api/runs/") :].strip("/")
                    self._send_json(200, service.get_run(run_id))
                elif path == "/api/suites":
                    self._send_json(200, service.get_suites())
                elif path == "/api/baselines":
                    self._send_json(200, service.list_baselines())
                elif path == "/api/targets":
                    self._send_json(200, service.get_targets())
                elif path == "/api/settings":
                    self._send_json(200, service.get_settings())
                elif not path.startswith("/api/") and self._serve_static(path):
                    return
                else:
                    self._send_json(404, {"error": f"Not found: {path}"})
            except ApiError as exc:
                self._send_json(exc.status, {"error": exc.message, "code": exc.code})
            except ContextProofError as exc:
                self._send_json(400, {"error": str(exc), "code": type(exc).__name__})
            except Exception as exc:
                self._send_json(500, {"error": str(exc), "code": "INTERNAL_ERROR"})

        def do_POST(self) -> None:  # noqa: N802
            path = unquote(urlparse(self.path).path)
            try:
                body = self._read_json_body()
                if path == "/api/plan":
                    self._send_json(200, service.plan_run(body))
                elif path == "/api/runs":
                    self._send_json(200, service.execute_run(body))
                elif path.startswith("/api/runs/") and path.endswith("/resume"):
                    run_id = path[len("/api/runs/") : -len("/resume")].strip("/")
                    self._send_json(200, service.resume_run(run_id))
                elif path == "/api/baselines":
                    self._send_json(200, service.create_baseline(body))
                elif path == "/api/compare":
                    self._send_json(200, service.compare_runs(body))
                elif path == "/api/targets/validate":
                    self._send_json(200, service.validate_targets(body))
                else:
                    self._send_json(404, {"error": f"Not found: {path}"})
            except ApiError as exc:
                self._send_json(exc.status, {"error": exc.message, "code": exc.code})
            except ContextProofError as exc:
                self._send_json(400, {"error": str(exc), "code": type(exc).__name__})
            except Exception as exc:
                self._send_json(500, {"error": str(exc), "code": "INTERNAL_ERROR"})

    return ContextProofHandler


def run_server(
    config_path: str | Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    frontend_dist: str | Path | None = None,
) -> ThreadingHTTPServer:
    """Instantiate a ThreadingHTTPServer for ContextProof API + optional static frontend."""
    svc = ContextProofService(config_path, frontend_dist=frontend_dist)
    return ThreadingHTTPServer((host, port), make_handler(svc))
