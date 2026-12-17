"""Local SQLite and canonical file artifact store for ContextProof runs."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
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
from contextproof.security import SecretRegistry

CURRENT_DB_VERSION = 2


def redact_secrets(obj: Any, registry: SecretRegistry | None = None) -> Any:
    """Recursively redact secret-like keys and registered secret values."""
    reg = registry or SecretRegistry()
    return reg.scrub_obj(obj)


def _atomic_write_text(path: Path, text: str) -> None:
    """Atomically replace a file with brief Windows lock retry."""
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(text, encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.02 * (attempt + 1))


class RunStore:
    """Manages canonical run directories and an index SQLite WAL ledger."""

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.output_dir / "contextproof.db"
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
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
            version = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if version < CURRENT_DB_VERSION:
                cols = {row[1] for row in conn.execute("PRAGMA table_info(runs)").fetchall()}
                for col_name, col_def in (
                    ("execution_mode", "TEXT DEFAULT 'context_stress'"),
                    ("profile_name", "TEXT"),
                    ("served_model", "TEXT"),
                    ("run_dir_rel", "TEXT"),
                    ("updated_at", "TEXT"),
                ):
                    if col_name not in cols:
                        conn.execute(f"ALTER TABLE runs ADD COLUMN {col_name} {col_def}")
                conn.execute(f"PRAGMA user_version = {CURRENT_DB_VERSION}")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC)"
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_results_case_id ON results(case_id)")

    def run_dir(self, run_id: str) -> Path:
        return self.output_dir / run_id

    def _rel_run_dir(self, rdir: Path) -> str:
        try:
            return os.path.relpath(rdir, self.output_dir)
        except ValueError:
            return str(rdir)

    def create_run(
        self,
        manifest: RunManifest,
        plan: RunPlan,
        *,
        profile_name: str | None = None,
    ) -> Path:
        with self._lock:
            rdir = self.run_dir(manifest.run_id)
            rdir.mkdir(parents=True, exist_ok=True)
            _atomic_write_text(rdir / "manifest.json", manifest.model_dump_json(indent=2))
            _atomic_write_text(rdir / "plan.json", plan.model_dump_json(indent=2))
            if not (rdir / "attempts.jsonl").exists():
                (rdir / "attempts.jsonl").write_text("", encoding="utf-8")
            if not (rdir / "results.jsonl").exists():
                (rdir / "results.jsonl").write_text("", encoding="utf-8")

            rel = self._rel_run_dir(rdir)
            now_iso = datetime.now(UTC).isoformat()
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO runs
                    (run_id, created_at, completed_at, status, model_id, config_hash, suite_hash,
                     run_dir, execution_mode, profile_name, served_model, run_dir_rel, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        manifest.execution_mode.value,
                        profile_name or plan.profile_name,
                        manifest.served_model,
                        rel,
                        now_iso,
                    ),
                )
            return rdir

    def write_attempt(self, attempt: AttemptRecord) -> None:
        with self._lock:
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
        with self._lock:
            manifest.status = RunStatus.RUNNING
            rdir = self.run_dir(manifest.run_id)
            _atomic_write_text(rdir / "manifest.json", manifest.model_dump_json(indent=2))
            with self._connect() as conn:
                conn.execute(
                    "UPDATE runs SET status = ?, updated_at = ? WHERE run_id = ?",
                    (RunStatus.RUNNING.value, datetime.now(UTC).isoformat(), manifest.run_id),
                )

    def mark_status(self, manifest: RunManifest, status: RunStatus) -> None:
        with self._lock:
            manifest.status = status
            rdir = self.run_dir(manifest.run_id)
            _atomic_write_text(rdir / "manifest.json", manifest.model_dump_json(indent=2))
            with self._connect() as conn:
                conn.execute(
                    "UPDATE runs SET status = ?, updated_at = ? WHERE run_id = ?",
                    (status.value, datetime.now(UTC).isoformat(), manifest.run_id),
                )

    def mark_interrupted_stale_runs(self) -> list[str]:
        """Mark stale running/stopping runs as interrupted after ungraceful shutdown."""
        interrupted_ids: list[str] = []
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, run_dir FROM runs WHERE status IN (?, ?)",
                (RunStatus.RUNNING.value, RunStatus.STOPPING.value),
            ).fetchall()
            now_iso = datetime.now(UTC).isoformat()
            for run_id, _ in rows:
                interrupted_ids.append(str(run_id))
                conn.execute(
                    "UPDATE runs SET status = ?, updated_at = ? WHERE run_id = ?",
                    (RunStatus.INTERRUPTED.value, now_iso, run_id),
                )
                rdir = self.run_dir(str(run_id))
                mpath = rdir / "manifest.json"
                if mpath.exists():
                    manifest = RunManifest.model_validate_json(mpath.read_text(encoding="utf-8"))
                    manifest.status = RunStatus.INTERRUPTED
                    _atomic_write_text(mpath, manifest.model_dump_json(indent=2))
        return interrupted_ids

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.run_id, r.created_at, r.completed_at, r.status, r.model_id,
                       r.execution_mode, r.profile_name, r.served_model, r.run_dir,
                       COALESCE(agg.result_count, 0),
                       COALESCE(agg.passed_count, 0),
                       COALESCE(agg.error_count, 0)
                FROM runs AS r
                LEFT JOIN (
                    SELECT run_id,
                           COUNT(*) AS result_count,
                           SUM(CASE WHEN passed = 1 THEN 1 ELSE 0 END) AS passed_count,
                           SUM(CASE WHEN execution_error IS NOT NULL THEN 1 ELSE 0 END) AS error_count
                    FROM results
                    GROUP BY run_id
                ) AS agg ON agg.run_id = r.run_id
                ORDER BY r.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "run_id": r[0],
                "created_at": r[1],
                "completed_at": r[2],
                "status": r[3],
                "model_id": r[4],
                "execution_mode": r[5],
                "profile_name": r[6],
                "served_model": r[7],
                "run_dir": r[8],
                "result_count": r[9],
                "passed_count": r[10],
                "error_count": r[11],
            }
            for r in rows
        ]

    def latest_run_id(self) -> str | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            if row:
                return str(row[0])
        latest = self.output_dir / "latest.json"
        if latest.exists():
            return str(json.loads(latest.read_text(encoding="utf-8")).get("run_id") or "")
        return None

    def write_results_atomic(self, run_id: str, results: list[VariantResult]) -> None:
        """Atomically write deduplicated results.jsonl and sync SQLite results table."""
        with self._lock:
            rdir = self.run_dir(run_id)
            content = "\n".join(r.model_dump_json() for r in results) + ("\n" if results else "")
            _atomic_write_text(rdir / "results.jsonl", content)

            rows = [
                (
                    res.run_id,
                    res.variant_key,
                    res.case_id,
                    (1 if res.answer_grade.passed else 0) if res.answer_grade is not None else None,
                    res.execution_error,
                    res.latency_ms,
                )
                for res in results
            ]
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO results
                    (run_id, variant_key, case_id, passed, execution_error, latency_ms)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )

    def write_result(self, result: VariantResult) -> None:
        with self._lock:
            rdir = self.run_dir(result.run_id)
            with (rdir / "results.jsonl").open("a", encoding="utf-8") as f:
                f.write(result.model_dump_json() + "\n")

            passed_int: int | None = None
            if result.answer_grade is not None:
                passed_int = 1 if result.answer_grade.passed else 0
            with self._connect() as conn:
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
        with self._lock:
            manifest.status = status
            now_iso = datetime.now(UTC).isoformat()
            manifest.completed_at = now_iso
            rdir = self.run_dir(manifest.run_id)
            _atomic_write_text(rdir / "manifest.json", manifest.model_dump_json(indent=2))
            if metrics is not None:
                _atomic_write_text(rdir / "metrics.json", metrics.model_dump_json(indent=2))
            if comparison is not None:
                _atomic_write_text(
                    rdir / "comparison.json", comparison.model_dump_json(indent=2)
                )
            if verdict is not None:
                _atomic_write_text(rdir / "verdict.json", verdict.model_dump_json(indent=2))

            with self._connect() as conn:
                conn.execute(
                    "UPDATE runs SET status = ?, completed_at = ?, served_model = ?, updated_at = ? "
                    "WHERE run_id = ?",
                    (status.value, now_iso, manifest.served_model, now_iso, manifest.run_id),
                )

            _atomic_write_text(
                self.output_dir / "latest.json",
                json.dumps(
                    {
                        "run_id": manifest.run_id,
                        "run_dir": str(rdir),
                        "run_dir_rel": self._rel_run_dir(rdir),
                    },
                    indent=2,
                ),
            )

    def _resolve_run_dir(self, run_id_or_path: str | Path) -> Path:
        candidate = Path(run_id_or_path)
        if candidate.is_dir():
            return candidate
        if candidate.is_file() and candidate.name == "manifest.json":
            return candidate.parent
        if candidate.is_file() and candidate.name == "latest.json":
            ptr = json.loads(candidate.read_text(encoding="utf-8"))
            raw_dir = Path(ptr["run_dir"])
            if raw_dir.is_dir():
                return raw_dir
            rel_dir = self.output_dir / raw_dir
            if rel_dir.is_dir():
                return rel_dir
            return self.run_dir(str(ptr.get("run_id", "")))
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
