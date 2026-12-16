"""Local SQLite and canonical file artifact store for ContextProof runs."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from contextproof.errors import StorageError
from contextproof.models import (
    AggregatedMetrics,
    AttemptRecord,
    ComparisonSummary,
    RunManifest,
    RunPlan,
    RunStatus,
    VariantResult,
    Verdict,
)

_SECRET_KEYS = {"authorization", "api_key", "apikey", "token", "secret", "password"}


def redact_secrets(obj: Any) -> Any:
    """Recursively redact secret-like keys from nested structures."""
    if isinstance(obj, dict):
        return {
            k: ("***REDACTED***" if k.lower() in _SECRET_KEYS else redact_secrets(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_secrets(x) for x in obj]
    return obj


class RunStore:
    """Manages canonical run directories and an index SQLite ledger."""

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.output_dir / "contextproof.db"
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    status TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    config_hash TEXT NOT NULL,
                    suite_hash TEXT NOT NULL,
                    run_dir TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS results (
                    run_id TEXT NOT NULL,
                    variant_key TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    passed INTEGER,
                    execution_error TEXT,
                    latency_ms REAL,
                    PRIMARY KEY (run_id, variant_key)
                )
                """
            )

    def run_dir(self, run_id: str) -> Path:
        return self.output_dir / run_id

    def create_run(self, manifest: RunManifest, plan: RunPlan) -> Path:
        rdir = self.run_dir(manifest.run_id)
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "manifest.json").write_text(
            manifest.model_dump_json(indent=2), encoding="utf-8"
        )
        (rdir / "plan.json").write_text(
            plan.model_dump_json(indent=2), encoding="utf-8"
        )
        (rdir / "attempts.jsonl").write_text("", encoding="utf-8")
        (rdir / "results.jsonl").write_text("", encoding="utf-8")

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO runs
                (run_id, created_at, completed_at, status, model_id, config_hash, suite_hash, run_dir)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    manifest.run_id,
                    manifest.created_at,
                    manifest.completed_at,
                    manifest.status.value,
                    manifest.model_id,
                    manifest.config_hash,
                    manifest.suite_hash,
                    str(rdir),
                ),
            )
        return rdir

    def write_attempt(self, attempt: AttemptRecord) -> None:
        rdir = self.run_dir(attempt.run_id)
        with (rdir / "attempts.jsonl").open("a", encoding="utf-8") as f:
            f.write(attempt.model_dump_json() + "\n")

    def load_attempts(self, run_id_or_path: str | Path) -> list[AttemptRecord]:
        rdir = self._resolve_run_dir(run_id_or_path)
        attempts_path = rdir / "attempts.jsonl"
        attempts: list[AttemptRecord] = []
        if attempts_path.exists():
            for line in attempts_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    attempts.append(AttemptRecord.model_validate_json(line))
        return attempts

    def mark_running(self, manifest: RunManifest) -> None:
        manifest.status = RunStatus.RUNNING
        rdir = self.run_dir(manifest.run_id)
        (rdir / "manifest.json").write_text(
            manifest.model_dump_json(indent=2), encoding="utf-8"
        )
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE runs SET status = ? WHERE run_id = ?",
                (RunStatus.RUNNING.value, manifest.run_id),
            )

    def write_results_atomic(self, run_id: str, results: list[VariantResult]) -> None:
        """Atomically write deduplicated results.jsonl and sync SQLite results table."""
        rdir = self.run_dir(run_id)
        tmp_path = rdir / "results.jsonl.tmp"
        content = "\n".join(r.model_dump_json() for r in results) + ("\n" if results else "")
        tmp_path.write_text(content, encoding="utf-8")
        os.replace(tmp_path, rdir / "results.jsonl")

        with sqlite3.connect(self.db_path) as conn:
            for res in results:
                passed_int: int | None = None
                if res.answer_grade is not None:
                    passed_int = 1 if res.answer_grade.passed else 0
                conn.execute(
                    """
                    INSERT OR REPLACE INTO results
                    (run_id, variant_key, case_id, passed, execution_error, latency_ms)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        res.run_id,
                        res.variant_key,
                        res.case_id,
                        passed_int,
                        res.execution_error,
                        res.latency_ms,
                    ),
                )

    def write_result(self, result: VariantResult) -> None:
        rdir = self.run_dir(result.run_id)
        with (rdir / "results.jsonl").open("a", encoding="utf-8") as f:
            f.write(result.model_dump_json() + "\n")

        passed_int: int | None = None
        if result.answer_grade is not None:
            passed_int = 1 if result.answer_grade.passed else 0
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO results
                (run_id, variant_key, case_id, passed, execution_error, latency_ms)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    result.run_id,
                    result.variant_key,
                    result.case_id,
                    passed_int,
                    result.execution_error,
                    result.latency_ms,
                ),
            )

    def finalize_run(
        self,
        manifest: RunManifest,
        status: RunStatus,
        metrics: AggregatedMetrics | None = None,
        comparison: ComparisonSummary | None = None,
        verdict: Verdict | None = None,
    ) -> None:
        manifest.status = status
        manifest.completed_at = datetime.now(UTC).isoformat()
        rdir = self.run_dir(manifest.run_id)
        (rdir / "manifest.json").write_text(
            manifest.model_dump_json(indent=2), encoding="utf-8"
        )
        if metrics is not None:
            (rdir / "metrics.json").write_text(
                metrics.model_dump_json(indent=2), encoding="utf-8"
            )
        if comparison is not None:
            (rdir / "comparison.json").write_text(
                comparison.model_dump_json(indent=2), encoding="utf-8"
            )
        if verdict is not None:
            (rdir / "verdict.json").write_text(
                verdict.model_dump_json(indent=2), encoding="utf-8"
            )

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE runs SET status = ?, completed_at = ? WHERE run_id = ?",
                (status.value, manifest.completed_at, manifest.run_id),
            )

        # Write latest pointer file
        (self.output_dir / "latest.json").write_text(
            json.dumps({"run_id": manifest.run_id, "run_dir": str(rdir)}, indent=2),
            encoding="utf-8",
        )

    def _resolve_run_dir(self, run_id_or_path: str | Path) -> Path:
        candidate = Path(run_id_or_path)
        if candidate.is_dir():
            return candidate
        if candidate.is_file() and candidate.name == "manifest.json":
            return candidate.parent
        if candidate.is_file() and candidate.name == "latest.json":
            ptr = json.loads(candidate.read_text(encoding="utf-8"))
            return Path(ptr["run_dir"])
        return self.run_dir(str(run_id_or_path))

    def load_run(self, run_id_or_path: str | Path) -> tuple[RunManifest, RunPlan, list[VariantResult]]:
        rdir = self._resolve_run_dir(run_id_or_path)
        manifest_path = rdir / "manifest.json"
        plan_path = rdir / "plan.json"
        results_path = rdir / "results.jsonl"
        if not manifest_path.exists() or not plan_path.exists():
            raise StorageError(f"Run artifacts not found in {rdir}")

        manifest = RunManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        plan = RunPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
        deduped: dict[str, VariantResult] = {}
        if results_path.exists():
            for line in results_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    item = VariantResult.model_validate_json(line)
                    deduped[item.variant_key] = item
        order = {v.variant_key: idx for idx, v in enumerate(plan.variants)}
        results = sorted(deduped.values(), key=lambda r: order.get(r.variant_key, len(order)))
        return manifest, plan, results
