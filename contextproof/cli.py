"""ContextProof Typer CLI."""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import typer

from contextproof import GRADER_VERSION, SCHEMA_VERSION
from contextproof.comparison.baseline import load_baseline, save_baseline
from contextproof.comparison.paired import calculate_deltas
from contextproof.config import (
    ModelConfig,
    hash_config,
    load_config,
    resolve_env_refs,
    validate_config,
)
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.errors import ConfigError, ContextBuildError, ContextProofError
from contextproof.evaluation.metrics import aggregate_metrics, grade_results
from contextproof.execution.runner import execute_plan
from contextproof.execution.store import RunStore
from contextproof.gate.policy import evaluate_policy
from contextproof.gate.verdict import format_verdict_summary
from contextproof.models import (
    ProvenanceLevel,
    RunManifest,
    RunStatus,
    VariantResult,
)
from contextproof.planning import build_run_plan
from contextproof.positional.comparison import compare_positional_profiles
from contextproof.positional.profiles import load_positional_profiles, validate_profile_pair
from contextproof.reporting.html_report import write_html_report
from contextproof.reporting.json_report import write_json_report
from contextproof.reporting.junit import write_junit_report
from contextproof.suite import hash_suite, load_suite, validate_suite
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget
from contextproof.tokenization import load_tokenizer

app = typer.Typer(
    name="contextproof",
    help="CI/CD-first long-context evaluation and regression testing.",
    no_args_is_help=True,
)
baseline_app = typer.Typer(help="Manage pinned evaluation baselines.")
app.add_typer(baseline_app, name="baseline")


def _load_and_prepare(
    config_path: Path, *, strict_env: bool = False
) -> tuple[object, list[str], dict, list]:
    cfg = load_config(config_path)
    cfg, unresolved = resolve_env_refs(cfg, strict=False)
    base_dir = config_path.resolve().parent
    warnings = validate_config(cfg, base_dir=base_dir, require_resolved_model=strict_env)
    corpus = load_source_manifest(base_dir / cfg.suite.corpus_dir)
    cases = load_suite(base_dir / cfg.suite.path)
    validate_suite(cases, corpus)
    return cfg, unresolved + warnings, corpus, cases


@app.command()
def init(
    directory: Path = typer.Option(Path("."), "--dir", help="Target directory to initialize."),
) -> None:
    """Create a starter ContextProof config, sample suite, corpus, and output folders."""
    directory.mkdir(parents=True, exist_ok=True)
    corpus_dir = directory / "corpus"
    corpus_dir.mkdir(exist_ok=True)
    (directory / "artifacts").mkdir(exist_ok=True)
    (directory / "baselines").mkdir(exist_ok=True)

    sample_doc = {
        "source_id": "sample-policy-v1",
        "title": "Sample Retention Policy",
        "effective_date": "2026-01-15",
        "revision": "v1",
        "content": "Standard audit logs are retained for 90 days in cold storage.",
        "evidence_blocks": {
            "sample-policy-v1": "Standard audit logs are retained for 90 days in cold storage."
        },
    }
    (corpus_dir / "manifest.json").write_text(json.dumps([sample_doc], indent=2), encoding="utf-8")

    sample_case = {
        "case_id": "SF-001",
        "task_family": "single_fact",
        "question": "How many days are standard audit logs retained?",
        "answerable": True,
        "answer_contract": {"type": "integer", "value": 90},
        "required_evidence_ids": ["sample-policy-v1"],
        "source_ids": ["sample-policy-v1"],
        "severity": "high",
        "tags": ["retention"],
    }
    (directory / "suite.jsonl").write_text(json.dumps(sample_case) + "\n", encoding="utf-8")

    sample_cfg = """project:
  name: contextproof-starter
  version: 1

suite:
  path: ./suite.jsonl
  corpus_dir: ./corpus

model:
  provider: openai-compatible
  base_url: ${CONTEXTPROOF_BASE_URL}
  model: ${CONTEXTPROOF_MODEL}
  api_key_env: CONTEXTPROOF_API_KEY
  tokenizer: tiktoken:cl100k_base
  context_limit: 16384
  timeout_seconds: 90
  generation:
    temperature: 0.0
    max_tokens: 256

experiment:
  profile: pr-smoke
  lengths: [0.50, 0.85]
  positions: [0.10, 0.50, 0.90]
  fillers: [neutral]
  seed: 20261215

gate:
  require_complete_coverage: true
  fail_on_critical_case_regression: true
  max_accuracy_drop: 0.05

report:
  output_dir: ./artifacts
  html: true
  json: true
  junit: true
"""
    (directory / "contextproof.yaml").write_text(sample_cfg, encoding="utf-8")
    typer.echo(f"Initialized ContextProof project in {directory.resolve()}")


@app.command()
def validate(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
) -> None:
    """Validate config schema, corpus hashes, suite contracts, and tokenizer."""
    try:
        cfg, warnings, corpus, cases = _load_and_prepare(config, strict_env=False)
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        ident = tok.tokenizer_identity()
        typer.echo(
            f"Valid: {len(cases)} cases, {len(corpus)} sources, "
            f"tokenizer={ident.backend}:{ident.name}"
        )
        for w in warnings:
            typer.echo(f"Warning: {w}")
    except ContextProofError as exc:
        typer.echo(f"Validation error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@app.command()
def doctor(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    check_endpoint: bool = typer.Option(False, "--check-endpoint", help="Probe configured endpoint."),
) -> None:
    """Check tokenizer, environment variables, and optional endpoint reachability."""
    try:
        cfg, warnings, corpus, cases = _load_and_prepare(config, strict_env=False)
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        ident = tok.tokenizer_identity()
        typer.echo(f"[OK] Tokenizer: {ident.backend}:{ident.name}")
        typer.echo(f"[OK] Suite & Corpus: {len(cases)} cases, {len(corpus)} sources")
        api_key_present = bool(os.environ.get(cfg.model.api_key_env))
        typer.echo(
            f"[{'OK' if api_key_present else 'WARN'}] Env {cfg.model.api_key_env}: "
            f"{'set' if api_key_present else 'not set'}"
        )
        for w in warnings:
            typer.echo(f"[WARN] {w}")

        if check_endpoint:
            cfg_strict, _ = resolve_env_refs(cfg, strict=True)
            url = cfg_strict.model.base_url.rstrip("/") + "/models"
            headers = {}
            key = os.environ.get(cfg_strict.model.api_key_env, "")
            if key:
                headers["Authorization"] = f"Bearer {key}"
            resp = httpx.get(url, headers=headers, timeout=10.0, verify=cfg_strict.model.verify_tls)
            typer.echo(f"[{'OK' if resp.status_code < 400 else 'WARN'}] Endpoint {url} -> HTTP {resp.status_code}")
    except Exception as exc:
        typer.echo(f"Doctor check failed: {exc}", err=True)
        raise typer.Exit(code=3) from exc


@app.command()
def plan(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    profile: str | None = typer.Option(None, "--profile", "-p", help="Override experiment profile."),
) -> None:
    """Build and display exact request and token budget without calling any endpoint."""
    try:
        cfg, _, corpus, cases = _load_and_prepare(config, strict_env=False)
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        run_plan = build_run_plan(
            cfg,
            cases,
            corpus,
            tok.tokenizer_identity(),
            profile_override=profile,
            tokenizer=tok,
        )
        typer.echo(f"Plan ID: {run_plan.plan_id}")
        typer.echo(f"Profile: {run_plan.profile_name}")
        typer.echo(f"Planned requests: {run_plan.total_requests}")
        typer.echo(f"Raw estimated input tokens: {run_plan.estimated_input_tokens}")
        typer.echo(
            f"Applied safety margin: {run_plan.token_safety_margin:.1%} "
            f"(+{run_plan.safety_margin_tokens} total tokens)"
        )
        typer.echo(f"Effective estimated input tokens: {run_plan.effective_estimated_input_tokens}")
        typer.echo(f"Configured context limit: {run_plan.model_context_limit}")
        typer.echo(f"Output reserve tokens: {run_plan.output_reserve_tokens}")
        typer.echo(
            f"Remaining estimated capacity (min): {run_plan.min_remaining_capacity_tokens}"
        )
        typer.echo(f"Estimated output tokens: {run_plan.estimated_output_tokens}")
        if run_plan.estimated_cost_usd is not None:
            typer.echo(f"Estimated cost (USD): ${run_plan.estimated_cost_usd:.6f}")
        for warn in run_plan.preflight_warnings:
            typer.echo(f"[WARN] {warn}")
    except ContextProofError as exc:
        typer.echo(f"Plan error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


def _validate_resume_compatibility(
    manifest: RunManifest,
    orig_plan: object,
    cfg: object,
    cases: list,
    corpus: dict,
    tok_ident: object,
    target_mode: str,
    profile_override: str | None,
) -> None:
    """Reject resuming if configuration, suite, corpus, or target identity changed."""
    if manifest.target_mode == "positional_compare":
        raise ConfigError("Cannot resume positional_compare runs via `contextproof run --resume-failed`")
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
    if profile_override and getattr(orig_plan, "profile_name", None) != profile_override:
        raise ConfigError(
            f"Resume incompatible: original profile={getattr(orig_plan, 'profile_name', None)}, "
            f"requested={profile_override}"
        )


@app.command()
def run(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    profile: str | None = typer.Option(None, "--profile", "-p", help="Experiment profile."),
    baseline: Path | None = typer.Option(None, "--baseline", "-b", help="Baseline JSON path."),
    resume_failed: bool = typer.Option(
        False,
        "--resume-failed",
        help="Resume failed or missing variants from an existing run without rerunning completed ones.",
    ),
    run_id: str | None = typer.Option(
        None,
        "--run-id",
        help="Run ID or run path to resume when --resume-failed is set (defaults to latest run).",
    ),
) -> None:
    """Execute planned variants against target endpoint, grade, compare, and gate."""
    try:
        cfg, warnings, corpus, cases = _load_and_prepare(config, strict_env=True)
        base_dir = config.resolve().parent
        tok = load_tokenizer(cfg.model.tokenizer, revision=cfg.model.tokenizer_revision)
        store = RunStore(base_dir / cfg.report.output_dir)

        target_mode = "application" if cfg.application.enabled else "reader"

        if resume_failed:
            target_ref: str | Path = run_id if run_id else (store.output_dir / "latest.json")
            manifest, run_plan, existing_results = store.load_run(target_ref)
            _validate_resume_compatibility(
                manifest,
                run_plan,
                cfg,
                cases,
                corpus,
                tok.tokenizer_identity(),
                target_mode,
                profile,
            )
            completed_keys = {
                r.variant_key for r in existing_results if r.execution_error is None
            }
            pending_count = sum(
                1 for v in run_plan.variants if v.variant_key not in completed_keys
            )
            attempts = store.load_attempts(manifest.run_id)
            attempt_offsets: dict[str, int] = {}
            for att in attempts:
                prev_max = attempt_offsets.get(att.variant_key, 0)
                if att.attempt_number > prev_max:
                    attempt_offsets[att.variant_key] = att.attempt_number
            rdir = store.run_dir(manifest.run_id)
            store.mark_running(manifest)
            typer.echo(
                f"Resuming {manifest.run_id}: {len(completed_keys)} completed skipped, "
                f"{pending_count} failed/missing to execute..."
            )
        else:
            run_plan = build_run_plan(
                cfg,
                cases,
                corpus,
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
            for warn in run_plan.preflight_warnings:
                typer.echo(f"[WARN] {warn}")
                warnings.append(warn)
            typer.echo(
                f"Executing {run_plan.total_requests} planned requests "
                f"(raw est. {run_plan.estimated_input_tokens}, "
                f"effective est. {run_plan.effective_estimated_input_tokens} input tokens)..."
            )
            existing_results = None
            attempt_offsets = {}

        if cfg.application.enabled:
            target = HttpApplicationTarget(cfg.application, base_dir=base_dir)
        else:
            target = OpenAICompatibleTarget(cfg.model)

        if not resume_failed:
            new_run_id = f"run-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
            manifest = RunManifest(
                run_id=new_run_id,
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
                existing_results=existing_results,
                initial_attempt_offsets=attempt_offsets,
            )
        finally:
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

        typer.echo(format_verdict_summary(verdict))
        typer.echo(f"Artifacts: {rdir}")
        raise typer.Exit(code=verdict.exit_code)
    except typer.Exit:
        raise
    except ContextProofError as exc:
        typer.echo(f"Run error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@baseline_app.command("save")
def baseline_save(
    name: str = typer.Option("main", "--name", "-n", help="Baseline name."),
    run_id: str | None = typer.Option(None, "--run", "-r", help="Run ID or dir (defaults to latest)."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Explicit output baseline JSON path."),
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
) -> None:
    """Pin a completed run as a versioned JSON baseline."""
    try:
        cfg = load_config(config)
        base_dir = config.resolve().parent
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
        save_baseline(out_path, manifest, metrics, results)
        typer.echo(f"Saved baseline to {out_path}")
    except ContextProofError as exc:
        typer.echo(f"Baseline save error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@app.command()
def compare(
    baseline: Path = typer.Option(..., "--baseline", "-b", help="Baseline JSON path."),
    candidate: Path = typer.Option(..., "--candidate", "-r", help="Candidate run dir or latest.json."),
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
) -> None:
    """Compare a candidate run against a pinned baseline and evaluate the release gate."""
    try:
        cfg = load_config(config)
        base_dir = config.resolve().parent
        store = RunStore(base_dir / cfg.report.output_dir)
        base_art = load_baseline(baseline)
        cand_manifest, cand_plan, cand_results = store.load_run(candidate)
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
        typer.echo(format_verdict_summary(verdict))
        typer.echo(
            f"Paired: {comp.paired_count}, Accuracy delta: {comp.accuracy_delta}, "
            f"Regressions: {len(comp.regressions)}"
        )
        raise typer.Exit(code=verdict.exit_code)
    except typer.Exit:
        raise
    except ContextProofError as exc:
        typer.echo(f"Compare error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@app.command("positional-compare")
def positional_compare(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    profile: str = typer.Option("rope-yarn", "--profile", "-p", help="Experiment profile."),
    profile_a: str | None = typer.Option(None, "--profile-a", help="First positional profile."),
    profile_b: str | None = typer.Option(None, "--profile-b", help="Second positional profile."),
) -> None:
    """Run paired evaluation across two positional profiles (e.g. native RoPE vs. YaRN)."""
    try:
        cfg, warnings, corpus, cases = _load_and_prepare(config, strict_env=True)
        prof_a, prof_b = load_positional_profiles(cfg, profile_a, profile_b)
        pair_warnings = validate_profile_pair(prof_a, prof_b)
        for w in pair_warnings:
            typer.echo(f"Warning: {w}")

        tok = load_tokenizer(
            prof_a.tokenizer or cfg.model.tokenizer,
            revision=prof_a.tokenizer_revision or cfg.model.tokenizer_revision,
        )
        run_plan = build_run_plan(
            cfg,
            cases,
            corpus,
            tok.tokenizer_identity(),
            profile_override=profile,
            positional_profile_names=[prof_a.name, prof_b.name],
            tokenizer=tok,
        )
        typer.echo(
            f"Positional compare '{prof_a.name}' vs '{prof_b.name}': "
            f"{run_plan.total_requests} planned requests"
        )

        base_dir = config.resolve().parent
        store = RunStore(base_dir / cfg.report.output_dir)
        run_id = f"pos-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        manifest = RunManifest(
            run_id=run_id,
            schema_version=SCHEMA_VERSION,
            grader_version=GRADER_VERSION,
            created_at=datetime.now(UTC).isoformat(),
            status=RunStatus.RUNNING,
            config_hash=hash_config(cfg),
            suite_hash=hash_suite(cases),
            corpus_hash=hash_sources(corpus),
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
        )
        rdir = store.create_run(manifest, run_plan)
        cases_by_id = {c.case_id: c for c in cases}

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
            warnings=warnings + pair_warnings,
        )
        typer.echo(json.dumps(pos_summary, indent=2))
        raise typer.Exit(code=verdict.exit_code)
    except typer.Exit:
        raise
    except ContextProofError as exc:
        typer.echo(f"Positional compare error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@app.command()
def report(
    run_ref: Path = typer.Option(..., "--run", "-r", help="Run directory or latest.json."),
    fmt: str = typer.Option("html", "--format", "-f", help="Output format: html, json, junit."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output file path."),
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
) -> None:
    """Render html, json, or junit report from canonical run records."""
    try:
        cfg = load_config(config)
        base_dir = config.resolve().parent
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
        elif fmt_l == "json":
            out = output or (rdir / "summary.json")
            write_json_report(out, manifest, metrics, verdict, results)
        elif fmt_l == "junit":
            out = output or (rdir / "junit.xml")
            write_junit_report(out, manifest, results, verdict)
        else:
            typer.echo(f"Unsupported report format: {fmt}", err=True)
            raise typer.Exit(code=3)
        typer.echo(f"Wrote {fmt_l} report: {out}")
    except typer.Exit:
        raise
    except ContextProofError as exc:
        typer.echo(f"Report error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@app.command()
def serve(
    config: Path = typer.Option(
        Path("examples/contextproof.yaml"), "--config", "-c", help="Config YAML path."
    ),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host (default loopback)."),
    port: int = typer.Option(8765, "--port", help="API port."),
    frontend_dist: Path | None = typer.Option(
        None, "--frontend-dist", help="Optional built frontend/dist directory."
    ),
) -> None:
    """Start the local ContextProof HTTP API server for the web workspace."""
    from contextproof.api import run_server

    dist_dir = frontend_dist
    if dist_dir is None:
        candidate = Path(__file__).resolve().parent.parent / "frontend" / "dist"
        if candidate.is_dir():
            dist_dir = candidate
    server = run_server(config, host=host, port=port, frontend_dist=dist_dir)
    typer.echo(f"ContextProof API listening on http://{host}:{port} (config={config})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("Shutting down ContextProof API...")
    finally:
        server.server_close()


if __name__ == "__main__":
    app()
