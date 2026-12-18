"""Headless ContextProof service layer shared identically by CLI and local FastAPI server."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from contextproof import GRADER_VERSION, SCHEMA_VERSION
from contextproof.comparison.baseline import BaselineArtifact, load_baseline, save_baseline
from contextproof.comparison.paired import calculate_deltas
from contextproof.config import (
    ContextProofConfig,
    ModelConfig,
    hash_config,
    load_config,
    resolve_env_refs,
    validate_config,
)
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.errors import ConfigError, ContextBuildError
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.models import (
    AggregatedMetrics,
    ComparisonSummary,
    ExecutionMode,
    ProvenanceLevel,
    RunManifest,
    RunPlan,
    RunStatus,
    SourceDocument,
    TestCase,
    TokenizerIdentity,
    VariantResult,
    Verdict,
)
from contextproof.planning import build_run_plan, resolve_execution_mode
from contextproof.positional.comparison import compare_positional_profiles
from contextproof.positional.profiles import load_positional_profiles, validate_profile_pair
from contextproof.reporting.html_report import write_html_report
from contextproof.reporting.json_report import write_json_report
from contextproof.reporting.junit import write_junit_report
from contextproof.security import SecretRegistry
from contextproof.suite import hash_suite, load_suite, validate_suite
from contextproof.targets.base import BaseTarget
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget
from contextproof.tokenization import load_tokenizer


@dataclass
class PreparedProject:
    config: ContextProofConfig
    raw_config: ContextProofConfig
    base_dir: Path
    warnings: list[str]
    corpus: dict[str, SourceDocument]
    cases: list[TestCase]
    secret_registry: SecretRegistry


@dataclass
class RunExecutionResult:
    manifest: RunManifest
    plan: RunPlan
    results: list[VariantResult]
    metrics: AggregatedMetrics
    comparison: ComparisonSummary | None
    verdict: Verdict
    run_dir: Path
    warnings: list[str]
    skipped_completed: int = 0
    pending_resumed: int = 0


def compute_prompt_template_hash(cases: list[TestCase]) -> str:
    """Compute a deterministic hash of all custom system/query prompt templates in suite."""
    templates = [
        {
            "case_id": c.case_id,
            "system_template": c.system_template,
            "query_template": c.query_template,
        }
        for c in cases
    ]
    return hashlib.sha256(json.dumps(templates, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def _apply_model_overrides(
    config: ContextProofConfig,
    model_overrides: dict[str, Any] | None,
) -> ContextProofConfig:
    if not model_overrides:
        return config
    updates = {k: v for k, v in model_overrides.items() if v is not None}
    if not updates:
        return config
    updated_model = config.model.model_copy(update=updates)
    return config.model_copy(update={"model": updated_model})


def load_and_prepare(
    config_path: Path,
    *,
    strict_env: bool = False,
    allow_drafts: bool = False,
    env: dict[str, str] | None = None,
    model_overrides: dict[str, Any] | None = None,
) -> PreparedProject:
    """Load YAML config, resolve env refs, validate semantic/suite/corpus contracts."""
    raw_cfg = _apply_model_overrides(load_config(config_path), model_overrides)
    cfg, unresolved = resolve_env_refs(raw_cfg, strict=False, env=env)
    base_dir = config_path.resolve().parent
    warnings = validate_config(cfg, base_dir=base_dir, require_resolved_model=strict_env)
    corpus = load_source_manifest(base_dir / cfg.suite.corpus_dir)
    cases = load_suite(base_dir / cfg.suite.path)
    validate_suite(cases, corpus, allow_drafts=allow_drafts)
    secret_reg = SecretRegistry.from_config(cfg, env=env)
    return PreparedProject(
        config=cfg,
        raw_config=raw_cfg,
        base_dir=base_dir,
        warnings=unresolved + warnings,
        corpus=corpus,
        cases=cases,
        secret_registry=secret_reg,
    )


def plan_project(
    config_path: Path,
    *,
    profile: str | None = None,
    allow_drafts: bool = False,
    model_overrides: dict[str, Any] | None = None,
) -> tuple[PreparedProject, RunPlan]:
    """Generate a zero-spend RunPlan from a config file."""
    prep = load_and_prepare(
        config_path,
        strict_env=False,
        allow_drafts=allow_drafts,
        model_overrides=model_overrides,
    )
    tok = load_tokenizer(prep.config.model.tokenizer, revision=prep.config.model.tokenizer_revision)
    run_plan = build_run_plan(
        prep.config,
        prep.cases,
        prep.corpus,
        tok.tokenizer_identity(),
        profile_override=profile,
        tokenizer=tok,
    )
    return prep, run_plan


def build_target(cfg: ContextProofConfig, base_dir: Path) -> BaseTarget:
    """Construct the concrete BaseTarget adapter matching config flags."""
    if cfg.hermes.enabled:
        from contextproof.targets.hermes_agent import HermesAgentTarget

        return HermesAgentTarget(cfg.hermes)
    if cfg.application.enabled:
        return HttpApplicationTarget(cfg.application, base_dir=base_dir)
    return OpenAICompatibleTarget(cfg.model)


def validate_resume_compatibility(
    manifest: RunManifest,
    orig_plan: RunPlan,
    cfg: ContextProofConfig,
    cases: list[TestCase],
    corpus: dict[str, SourceDocument],
    tok_ident: TokenizerIdentity,
    target_mode: str,
    profile_override: str | None,
) -> None:
    """Reject resuming if configuration, suite, corpus, or target identity changed."""
    if manifest.target_mode == "positional_compare":
        raise ConfigError(
            "Cannot resume positional_compare runs via `contextproof run --resume-failed`"
        )
    if manifest.target_mode != target_mode:
        raise ConfigError(
            f"Resume incompatible: original target_mode={manifest.target_mode}, current={target_mode}"
        )
    if manifest.config_hash != hash_config(cfg):
        raise ConfigError("Resume incompatible: configuration hash differs from original run")
    if manifest.suite_hash != hash_suite(cases):
        raise ConfigError("Resume incompatible: suite hash differs from original run")
    if manifest.corpus_hash != hash_sources(corpus):
        raise ConfigError("Resume incompatible: corpus hash differs from original run")
    if manifest.model_id != cfg.model.model:
        raise ConfigError(
            f"Resume incompatible: original model={manifest.model_id}, current={cfg.model.model}"
        )
    if manifest.tokenizer != tok_ident:
        raise ConfigError("Resume incompatible: tokenizer differs from original run")
    if manifest.context_limit is not None and manifest.context_limit != cfg.model.context_limit:
        raise ConfigError(
            f"Resume incompatible: original context_limit={manifest.context_limit}, "
            f"current={cfg.model.context_limit}"
        )
    if profile_override and orig_plan.profile_name != profile_override:
        raise ConfigError(
            f"Resume incompatible: original profile={orig_plan.profile_name}, "
            f"requested={profile_override}"
        )


def _target_mode_for(cfg: ContextProofConfig) -> str:
    if cfg.hermes.enabled:
        return "hermes_agent"
    if cfg.application.enabled:
        return "application"
    return "reader"


def _write_reports(
    rdir: Path,
    cfg: ContextProofConfig,
    manifest: RunManifest,
    run_plan: RunPlan,
    metrics: AggregatedMetrics,
    verdict: Verdict,
    results: list[VariantResult],
    comparison: ComparisonSummary | None,
    warnings: list[str],
) -> None:
    if cfg.report.json_report:
        write_json_report(rdir / "summary.json", manifest, metrics, verdict, results, comparison)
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


def run_project(
    config_path: Path,
    *,
    profile: str | None = None,
    baseline: Path | None = None,
    resume_failed: bool = False,
    run_id: str | None = None,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[VariantResult], None] | None = None,
    on_run_started: Callable[[RunManifest, RunPlan, int, int], None] | None = None,
    target_override: BaseTarget | None = None,
    env: dict[str, str] | None = None,
    model_overrides: dict[str, Any] | None = None,
) -> RunExecutionResult:
    """Execute or resume a full evaluation run, grade, compare, gate, and write artifacts."""
    prep = load_and_prepare(
        config_path,
        strict_env=True,
        env=env,
        model_overrides=model_overrides,
    )
    cfg = prep.config
    base_dir = prep.base_dir
    tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
    store = RunStore(base_dir / cfg.report.output_dir)
    target_mode = _target_mode_for(cfg)
    exec_mode: ExecutionMode = resolve_execution_mode(cfg)

    skipped_completed = 0
    pending_resumed = 0

    if resume_failed:
        fallback_id = store.latest_run_id()
        target_ref: str | Path = run_id or (
            fallback_id if fallback_id else (store.output_dir / "latest.json")
        )
        manifest, run_plan, existing_results = store.load_run(target_ref)
        validate_resume_compatibility(
            manifest,
            run_plan,
            cfg,
            prep.cases,
            prep.corpus,
            tok.tokenizer_identity(),
            target_mode,
            profile,
        )
        completed_keys = {r.variant_key for r in existing_results if r.execution_error is None}
        skipped_completed = len(completed_keys)
        pending_resumed = sum(1 for v in run_plan.variants if v.variant_key not in completed_keys)
        attempts = store.load_attempts(manifest.run_id)
        attempt_offsets: dict[str, int] = {}
        for att in attempts:
            prev_max = attempt_offsets.get(att.variant_key, 0)
            if att.attempt_number > prev_max:
                attempt_offsets[att.variant_key] = att.attempt_number
        rdir = store.run_dir(manifest.run_id)
        store.mark_running(manifest)
    else:
        run_plan = build_run_plan(
            cfg,
            prep.cases,
            prep.corpus,
            tok.tokenizer_identity(),
            profile_override=profile,
            tokenizer=tok,
        )
        if run_plan.min_remaining_capacity_tokens < 0:
            raise ContextBuildError(
                run_plan.preflight_warnings[0]
                if run_plan.preflight_warnings
                else "Effective input tokens exceed configured model context_limit"
            )
        prep.warnings.extend(run_plan.preflight_warnings)
        existing_results = None
        attempt_offsets = {}

    target = target_override if target_override is not None else build_target(cfg, base_dir)

    if not resume_failed:
        new_run_id = f"run-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        manifest = RunManifest(
            run_id=new_run_id,
            schema_version=SCHEMA_VERSION,
            grader_version=GRADER_VERSION,
            created_at=datetime.now(UTC).isoformat(),
            status=RunStatus.RUNNING,
            config_hash=hash_config(cfg),
            suite_hash=hash_suite(prep.cases),
            corpus_hash=hash_sources(prep.corpus),
            model_id=cfg.hermes.model or cfg.model.model if cfg.hermes.enabled else cfg.model.model,
            model_revision=cfg.model.model_revision,
            tokenizer=tok.tokenizer_identity(),
            context_limit=cfg.model.context_limit,
            endpoint_identity=target.endpoint_identity(),
            generation_params=cfg.model.generation.model_dump(),
            target_mode=target_mode,
            execution_mode=exec_mode,
            isolation_tier=cfg.hermes.isolation_tier if cfg.hermes.enabled else None,
            prompt_template_hash=compute_prompt_template_hash(prep.cases),
        )
        rdir = store.create_run(manifest, run_plan, profile_name=run_plan.profile_name)

    if on_run_started is not None:
        on_run_started(manifest, run_plan, skipped_completed, pending_resumed)

    cases_by_id = {c.case_id: c for c in prep.cases}
    try:
        results = execute_plan(
            plan=run_plan,
            manifest=manifest,
            cases_by_id=cases_by_id,
            corpus=prep.corpus,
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
            initial_attempt_offsets=attempt_offsets,
            concurrency=cfg.experiment.concurrency,
            cancel_event=cancel_event,
            secret_registry=prep.secret_registry,
            on_progress=on_progress,
            allow_unsafe_agent=cfg.hermes.allow_unsafe_agent,
        )
    finally:
        if target_override is None:
            target.close()

    grade_results(results, cases_by_id)
    store.write_results_atomic(manifest.run_id, results)

    metrics = aggregate_metrics(
        results,
        run_plan.total_requests,
        pricing=cfg.pricing,
        model_context_limit=run_plan.model_context_limit,
    )
    baseline_path = baseline or (
        base_dir / cfg.comparison.baseline_path if cfg.comparison.baseline_path else None
    )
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
    if cancel_event is not None and cancel_event.is_set():
        final_status = RunStatus.CANCELLED
    elif verdict.exit_code == 3:
        final_status = RunStatus.FAILED
    else:
        final_status = RunStatus.COMPLETED

    store.finalize_run(
        manifest, final_status, metrics=metrics, comparison=comparison, verdict=verdict
    )
    _write_reports(
        rdir, cfg, manifest, run_plan, metrics, verdict, results, comparison, prep.warnings
    )

    return RunExecutionResult(
        manifest=manifest,
        plan=run_plan,
        results=results,
        metrics=metrics,
        comparison=comparison,
        verdict=verdict,
        run_dir=rdir,
        warnings=prep.warnings,
        skipped_completed=skipped_completed,
        pending_resumed=pending_resumed,
    )


def save_baseline_from_run(
    config_path: Path,
    *,
    name: str = "main",
    run_id: str | None = None,
    output: Path | None = None,
) -> Path:
    """Save a completed run as a pinned JSON baseline."""
    cfg = load_config(config_path)
    base_dir = config_path.resolve().parent
    store = RunStore(base_dir / cfg.report.output_dir)
    target_ref: str | Path = run_id if run_id else (store.output_dir / "latest.json")
    manifest, plan_obj, results = store.load_run(target_ref)
    metrics = aggregate_metrics(
        results,
        plan_obj.total_requests,
        pricing=cfg.pricing,
        model_context_limit=plan_obj.model_context_limit,
    )
    if output is not None:
        out_path = output
    elif cfg.comparison.baseline_path:
        out_path = (base_dir / cfg.comparison.baseline_path).parent / f"{name}.json"
    else:
        out_path = base_dir / "baselines" / f"{name}.json"
    return save_baseline(out_path, manifest, metrics, results)


def compare_run_to_baseline(
    config_path: Path,
    baseline_path: Path,
    candidate_ref: str | Path,
) -> tuple[ComparisonSummary, Verdict]:
    """Compare a stored candidate run against a baseline JSON artifact."""
    cfg = load_config(config_path)
    base_dir = config_path.resolve().parent
    store = RunStore(base_dir / cfg.report.output_dir)
    base_art: BaselineArtifact = load_baseline(baseline_path)
    cand_manifest, cand_plan, cand_results = store.load_run(candidate_ref)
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
    return comp, verdict


def positional_compare_project(
    config_path: Path,
    *,
    profile: str = "rope-yarn",
    profile_a: str | None = None,
    profile_b: str | None = None,
) -> tuple[dict[str, Any], Verdict, Path, list[str]]:
    """Execute paired evaluation across two positional profiles."""
    prep = load_and_prepare(config_path, strict_env=True)
    cfg = prep.config
    prof_a, prof_b = load_positional_profiles(cfg, profile_a, profile_b)
    pair_warnings = validate_profile_pair(prof_a, prof_b)

    tok = load_tokenizer(
        prof_a.tokenizer or cfg.model.tokenizer,
        revision=prof_a.tokenizer_revision or cfg.model.tokenizer_revision,
    )
    run_plan = build_run_plan(
        cfg,
        prep.cases,
        prep.corpus,
        tok.tokenizer_identity(),
        profile_override=profile,
        positional_profile_names=[prof_a.name, prof_b.name],
        tokenizer=tok,
    )

    store = RunStore(prep.base_dir / cfg.report.output_dir)
    run_id = f"pos-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    manifest = RunManifest(
        run_id=run_id,
        schema_version=SCHEMA_VERSION,
        grader_version=GRADER_VERSION,
        created_at=datetime.now(UTC).isoformat(),
        status=RunStatus.RUNNING,
        config_hash=hash_config(cfg),
        suite_hash=hash_suite(prep.cases),
        corpus_hash=hash_sources(prep.corpus),
        model_id=f"{prof_a.model} vs {prof_b.model}",
        tokenizer=tok.tokenizer_identity(),
        context_limit=min(prof_a.context_limit, prof_b.context_limit),
        endpoint_identity=f"{prof_a.base_url} | {prof_b.base_url}",
        positional_profile_name=f"{prof_a.name}_vs_{prof_b.name}",
        positional_provenance=ProvenanceLevel.DECLARED,
        positional_metadata={
            prof_a.name: prof_a.model_dump(),
            prof_b.name: prof_b.model_dump(),
        },
        target_mode="positional_compare",
        prompt_template_hash=compute_prompt_template_hash(prep.cases),
    )
    rdir = store.create_run(manifest, run_plan, profile_name=run_plan.profile_name)
    cases_by_id = {c.case_id: c for c in prep.cases}

    all_results: list[VariantResult] = []
    for prof in (prof_a, prof_b):
        sub_plan = run_plan.model_copy(
            update={"variants": [v for v in run_plan.variants if v.positional_profile_name == prof.name]}
        )
        m_cfg = ModelConfig(
            base_url=prof.base_url,
            model=prof.model,
            model_revision=prof.model_revision,
            api_key_env=prof.api_key_env,
            tokenizer=prof.tokenizer or cfg.model.tokenizer,
            context_limit=prof.context_limit,
            generation=cfg.model.generation,
        )
        target = OpenAICompatibleTarget(m_cfg)
        try:
            part = execute_plan(
                plan=sub_plan,
                manifest=manifest,
                cases_by_id=cases_by_id,
                corpus=prep.corpus,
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
                concurrency=cfg.experiment.concurrency,
                secret_registry=prep.secret_registry,
            )
            all_results.extend(part)
        finally:
            target.close()

    grade_results(all_results, cases_by_id)
    pos_summary = compare_positional_profiles(all_results, prof_a.name, prof_b.name)
    (rdir / "positional_comparison.json").write_text(
        json.dumps(pos_summary, indent=2), encoding="utf-8"
    )
    metrics = aggregate_metrics(
        all_results,
        run_plan.total_requests,
        pricing=cfg.pricing,
        model_context_limit=run_plan.model_context_limit,
    )
    verdict = evaluate_policy(metrics, None, cfg.gate, baseline_expected=False)
    store.finalize_run(manifest, RunStatus.COMPLETED, metrics=metrics, verdict=verdict)
    write_html_report(
        rdir / "report.html",
        manifest,
        run_plan,
        metrics,
        verdict,
        all_results,
        warnings=prep.warnings + pair_warnings,
    )
    return pos_summary, verdict, rdir, pair_warnings


def regenerate_report(
    config_path: Path,
    run_ref: Path | str,
    *,
    fmt: str = "html",
    output: Path | None = None,
) -> Path:
    """Render html, json, or junit report from canonical persisted run records."""
    cfg = load_config(config_path)
    base_dir = config_path.resolve().parent
    store = RunStore(base_dir / cfg.report.output_dir)
    manifest, plan_obj, results = store.load_run(run_ref)
    metrics = aggregate_metrics(
        results,
        plan_obj.total_requests,
        pricing=cfg.pricing,
        model_context_limit=plan_obj.model_context_limit,
    )
    verdict = evaluate_policy(metrics, None, cfg.gate, baseline_expected=False)
    rdir = store.run_dir(manifest.run_id)
    fmt_l = fmt.casefold()
    if fmt_l == "html":
        out = output or (rdir / "report.html")
        write_html_report(out, manifest, plan_obj, metrics, verdict, results)
        return out
    if fmt_l == "json":
        out = output or (rdir / "summary.json")
        write_json_report(out, manifest, metrics, verdict, results)
        return out
    if fmt_l == "junit":
        out = output or (rdir / "junit.xml")
        write_junit_report(out, manifest, results, verdict)
        return out
    raise ConfigError(f"Unsupported report format: {fmt}")


def check_endpoint_health(config_path: Path) -> tuple[str, int]:
    """Probe configured endpoint /models or /v1/health cleanly."""
    import httpx

    prep = load_and_prepare(config_path, strict_env=True)
    cfg = prep.config
    if cfg.hermes.enabled:
        url = cfg.hermes.url.rstrip("/") + "/v1/health"
        headers: dict[str, str] = {}
        key = os.environ.get(cfg.hermes.api_key_env, "")
        if key:
            headers["Authorization"] = f"Bearer {key}"
        resp = httpx.get(url, headers=headers, timeout=10.0, verify=cfg.hermes.verify_tls)
        return url, resp.status_code

    url = cfg.model.base_url.rstrip("/") + "/models"
    headers = {}
    key = os.environ.get(cfg.model.api_key_env, "")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    resp = httpx.get(url, headers=headers, timeout=10.0, verify=cfg.model.verify_tls)
    return url, resp.status_code
