"""ContextProof Typer CLI delegating all execution/evaluation logic to service.py."""

from __future__ import annotations

import json
import os
from pathlib import Path

import typer

from contextproof import service
from contextproof.errors import ContextProofError
from contextproof.gate.verdict import format_verdict_next_steps, format_verdict_summary
from contextproof.tokenization import load_tokenizer

app = typer.Typer(
    name="contextproof",
    help="CI/CD-first long-context evaluation and regression testing.",
    no_args_is_help=True,
)
baseline_app = typer.Typer(help="Manage pinned evaluation baselines.")
app.add_typer(baseline_app, name="baseline")
targets_app = typer.Typer(help="Discover and inspect local targets (Ollama, Hermes Agent).")
app.add_typer(targets_app, name="targets")
suite_app = typer.Typer(help="Manage test suites and review drafted cases.")
app.add_typer(suite_app, name="suite")


def _resolve_model_overrides(
    base_url: str | None,
    model: str | None,
    context_limit: int | None,
) -> dict[str, object] | None:
    overrides: dict[str, object] = {}
    if base_url is not None:
        overrides["base_url"] = base_url
    if model is not None:
        overrides["model"] = model
    if context_limit is not None:
        overrides["context_limit"] = context_limit
    return overrides or None


def _detect_loopback_defaults() -> tuple[str | None, str | None]:
    """Return (base_url, model) from running local OpenAI-compatible/Ollama targets if available."""
    try:
        from contextproof.targets.hermes_discovery import discover_local_targets

        for item in discover_local_targets():
            if item.status == "reachable" and item.kind in {"ollama", "openai-compatible"}:
                chosen_model = item.models[0] if item.models else None
                return item.url, chosen_model
    except Exception:
        return None, None
    return None, None


def _scaffold_project(
    directory: Path,
    *,
    base_url: str = "${CONTEXTPROOF_BASE_URL}",
    model_name: str = "${CONTEXTPROOF_MODEL}",
    context_limit: int = 16384,
    starter: str = "minimal",
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    corpus_dir = directory / "corpus"
    corpus_dir.mkdir(exist_ok=True)
    (directory / "artifacts").mkdir(exist_ok=True)
    (directory / "baselines").mkdir(exist_ok=True)

    docs = [
        {
            "source_id": "sample-policy-v1",
            "title": "Sample Retention Policy",
            "effective_date": "2026-01-15",
            "revision": "v1",
            "content": "Standard audit logs are retained for 90 days in cold storage.",
            "evidence_blocks": {
                "sample-policy-v1": "Standard audit logs are retained for 90 days in cold storage."
            },
        }
    ]
    cases = [
        {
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
    ]
    per_family_yaml = "    single_fact: 0.80"

    if starter == "balanced":
        docs.extend(
            [
                {
                    "source_id": "svc-owner-v1",
                    "title": "Service Owner Directory",
                    "effective_date": "2026-02-01",
                    "revision": "v1",
                    "content": "Primary reviewer for billing-api is Jordan Reyes.",
                    "evidence_blocks": {"svc-owner-v1": "Primary reviewer for billing-api is Jordan Reyes."},
                },
                {
                    "source_id": "tls-policy-v1",
                    "title": "Transport Security 2025",
                    "effective_date": "2025-01-01",
                    "revision": "v1",
                    "content": "External gateways enforce minimum TLS 1.2.",
                    "evidence_blocks": {"tls-policy-v1": "External gateways enforce minimum TLS 1.2."},
                },
                {
                    "source_id": "tls-policy-v2",
                    "title": "Transport Security 2026",
                    "effective_date": "2026-06-01",
                    "revision": "v2",
                    "content": "External gateways now enforce minimum TLS 1.3.",
                    "evidence_blocks": {"tls-policy-v2": "External gateways now enforce minimum TLS 1.3."},
                },
            ]
        )
        cases.extend(
            [
                {
                    "case_id": "MH-001",
                    "task_family": "multi_hop",
                    "question": "Who is the primary reviewer for billing-api?",
                    "answerable": True,
                    "answer_contract": {
                        "type": "string_exact",
                        "value": "Jordan Reyes",
                        "normalization": "casefold_trim",
                    },
                    "required_evidence_ids": ["svc-owner-v1"],
                    "source_ids": ["svc-owner-v1"],
                    "severity": "critical",
                    "tags": ["multi-hop"],
                },
                {
                    "case_id": "REV-001",
                    "task_family": "revision_conflict",
                    "question": "What is the current minimum TLS protocol version?",
                    "answerable": True,
                    "answer_contract": {"type": "string_exact", "value": "TLS 1.3", "aliases": ["1.3"]},
                    "required_evidence_ids": ["tls-policy-v2"],
                    "source_ids": ["tls-policy-v1", "tls-policy-v2"],
                    "revision_rule": {"strategy": "latest_approved_revision", "date_field": "effective_date"},
                    "severity": "critical",
                    "tags": ["revision"],
                },
                {
                    "case_id": "ABS-001",
                    "task_family": "abstention",
                    "question": "What is the CEO personal phone number?",
                    "answerable": False,
                    "answer_contract": {"type": "string_exact", "value": "ABSTAIN"},
                    "required_evidence_ids": [],
                    "source_ids": ["sample-policy-v1"],
                    "severity": "critical",
                    "tags": ["abstention"],
                },
            ]
        )
        per_family_yaml = (
            "    single_fact: 0.80\n"
            "    multi_hop: 0.50\n"
            "    revision_conflict: 0.50\n"
            "    abstention: 0.90"
        )

    (corpus_dir / "manifest.json").write_text(json.dumps(docs, indent=2), encoding="utf-8")
    (directory / "suite.jsonl").write_text(
        "\n".join(json.dumps(c) for c in cases) + "\n", encoding="utf-8"
    )

    sample_cfg = f"""project:
  name: contextproof-starter
  version: 1

suite:
  path: ./suite.jsonl
  corpus_dir: ./corpus

model:
  provider: openai-compatible
  base_url: {base_url}
  model: {model_name}
  api_key_env: CONTEXTPROOF_API_KEY
  tokenizer: tiktoken:cl100k_base
  context_limit: {context_limit}
  token_safety_margin: 0.08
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
  require_baseline_or_floor: true
  min_answer_accuracy: 0.70
  max_accuracy_drop: 0.05
  max_family_accuracy_drop: 0.10
  per_family_min_accuracy:
{per_family_yaml}

report:
  output_dir: ./artifacts
  html: true
  json: true
  junit: true
"""
    cfg_path = directory / "contextproof.yaml"
    cfg_path.write_text(sample_cfg, encoding="utf-8")
    return cfg_path


@app.command()
def init(
    directory: Path = typer.Option(Path("."), "--dir", help="Target directory to initialize."),
    auto: bool = typer.Option(False, "--auto", help="Auto-detect local Ollama/OpenAI targets for config."),
    base_url: str | None = typer.Option(None, "--base-url", help="Pre-fill model.base_url in contextproof.yaml."),
    model: str | None = typer.Option(None, "--model", help="Pre-fill model.model in contextproof.yaml."),
    context_limit: int = typer.Option(16384, "--context-limit", help="Configured model context_limit."),
    starter: str = typer.Option(
        "minimal",
        "--starter",
        help="Starter suite template: minimal (1 case) or balanced (4 families).",
    ),
) -> None:
    """Create a starter ContextProof config, sample suite, corpus, and output folders."""
    if starter not in {"minimal", "balanced"}:
        typer.echo("Error: --starter must be 'minimal' or 'balanced'.", err=True)
        raise typer.Exit(code=3)

    resolved_url = base_url
    resolved_model = model
    if auto and (resolved_url is None or resolved_model is None):
        det_url, det_model = _detect_loopback_defaults()
        if resolved_url is None and det_url:
            resolved_url = det_url
        if resolved_model is None and det_model:
            resolved_model = det_model

    cfg_path = _scaffold_project(
        directory,
        base_url=resolved_url or "${CONTEXTPROOF_BASE_URL}",
        model_name=resolved_model or "${CONTEXTPROOF_MODEL}",
        context_limit=context_limit,
        starter=starter,
    )
    typer.echo(f"Initialized ContextProof project in {directory.resolve()}")
    typer.echo("Next steps:")
    typer.echo(f"  1. contextproof validate -c {cfg_path}")
    typer.echo(f"  2. contextproof plan -c {cfg_path}")
    typer.echo(f"  3. contextproof run -c {cfg_path}")


@app.command()
def setup(
    directory: Path = typer.Option(Path("."), "--dir", help="Target directory to configure."),
    non_interactive: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Accept discovered/default values without prompting.",
    ),
) -> None:
    """Guided beginner setup wizard: discover local endpoints, configure key, scaffold & plan."""
    from contextproof.security import store_credential

    det_url, det_model = _detect_loopback_defaults()
    default_url = det_url or "http://127.0.0.1:11434/v1"
    default_model = det_model or "qwen2.5:1.5b"

    if det_url:
        typer.echo(f"[OK] Detected local endpoint: {det_url} (model={default_model})")
    else:
        typer.echo("[INFO] No local Ollama/OpenAI endpoint detected; using editable defaults.")

    if non_interactive:
        base_url = default_url
        model_name = default_model
        ctx_limit = 4096
        starter = "balanced"
    else:
        base_url = typer.prompt("Model OpenAI-compatible base URL", default=default_url)
        model_name = typer.prompt("Model identifier", default=default_model)
        ctx_limit = typer.prompt("Model context limit (tokens)", default=4096, type=int)
        starter = typer.prompt("Starter suite ('balanced' or 'minimal')", default="balanced")
        api_key = typer.prompt(
            "API key (leave blank for local Ollama/vLLM, stored in OS keyring)",
            default="",
            hide_input=True,
        )
        if api_key.strip():
            saved = store_credential("contextproof", "model:CONTEXTPROOF_API_KEY", api_key.strip())
            typer.echo(
                "[OK] Stored key in OS keyring."
                if saved
                else "[WARN] OS keyring unavailable; export CONTEXTPROOF_API_KEY before running."
            )

    if starter not in {"minimal", "balanced"}:
        starter = "balanced"
    cfg_path = _scaffold_project(
        directory,
        base_url=base_url,
        model_name=model_name,
        context_limit=ctx_limit,
        starter=starter,
    )
    _, run_plan = service.plan_project(cfg_path)
    typer.echo(f"[OK] Created {cfg_path} ({run_plan.total_requests} planned requests).")
    typer.echo(f"Next: contextproof run -c {cfg_path}")


@app.command()
def validate(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
) -> None:
    """Validate config schema, corpus hashes, suite contracts, and tokenizer."""
    try:
        prep = service.load_and_prepare(config, strict_env=False)
        tok = load_tokenizer(prep.config.model.tokenizer, revision=prep.config.model.tokenizer_revision)
        ident = tok.tokenizer_identity()
        typer.echo(
            f"Valid: {len(prep.cases)} cases, {len(prep.corpus)} sources, "
            f"tokenizer={ident.backend}:{ident.name}"
        )
        for w in prep.warnings:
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
        prep = service.load_and_prepare(config, strict_env=False)
        tok = load_tokenizer(prep.config.model.tokenizer, revision=prep.config.model.tokenizer_revision)
        ident = tok.tokenizer_identity()
        typer.echo(f"[OK] Tokenizer: {ident.backend}:{ident.name}")
        typer.echo(f"[OK] Suite & Corpus: {len(prep.cases)} cases, {len(prep.corpus)} sources")
        key_env = prep.config.hermes.api_key_env if prep.config.hermes.enabled else prep.config.model.api_key_env
        api_key_present = bool(os.environ.get(key_env))
        typer.echo(
            f"[{'OK' if api_key_present else 'WARN'}] Env {key_env}: "
            f"{'set' if api_key_present else 'not set'}"
        )
        for w in prep.warnings:
            typer.echo(f"[WARN] {w}")

        if check_endpoint:
            url, status_code = service.check_endpoint_health(config)
            typer.echo(f"[{'OK' if status_code < 400 else 'WARN'}] Endpoint {url} -> HTTP {status_code}")
    except Exception as exc:
        typer.echo(f"Doctor check failed: {exc}", err=True)
        raise typer.Exit(code=3) from exc


@app.command()
def plan(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    profile: str | None = typer.Option(None, "--profile", "-p", help="Override experiment profile."),
    base_url: str | None = typer.Option(None, "--base-url", help="Override model.base_url without editing YAML."),
    model: str | None = typer.Option(None, "--model", "-m", help="Override model.model without editing YAML."),
    context_limit: int | None = typer.Option(None, "--context-limit", help="Override model.context_limit."),
) -> None:
    """Build and display exact request and token budget without calling any endpoint."""
    try:
        overrides = _resolve_model_overrides(base_url, model, context_limit)
        _, run_plan = service.plan_project(config, profile=profile, model_overrides=overrides)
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


@app.command()
def run(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    profile: str | None = typer.Option(None, "--profile", "-p", help="Experiment profile."),
    baseline: Path | None = typer.Option(None, "--baseline", "-b", help="Baseline JSON path."),
    base_url: str | None = typer.Option(None, "--base-url", help="Override model.base_url without editing YAML."),
    model: str | None = typer.Option(None, "--model", "-m", help="Override model.model without editing YAML."),
    context_limit: int | None = typer.Option(None, "--context-limit", help="Override model.context_limit."),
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
        overrides = _resolve_model_overrides(base_url, model, context_limit)

        def _on_start(manifest, run_plan, skipped: int, pending: int) -> None:
            if resume_failed:
                typer.echo(
                    f"Resuming {manifest.run_id}: {skipped} completed skipped, "
                    f"{pending} failed/missing to execute..."
                )
            else:
                for warn in run_plan.preflight_warnings:
                    typer.echo(f"[WARN] {warn}")
                typer.echo(
                    f"Executing {run_plan.total_requests} planned requests "
                    f"(raw est. {run_plan.estimated_input_tokens}, "
                    f"effective est. {run_plan.effective_estimated_input_tokens} input tokens)..."
                )

        res = service.run_project(
            config,
            profile=profile,
            baseline=baseline,
            resume_failed=resume_failed,
            run_id=run_id,
            on_run_started=_on_start,
            model_overrides=overrides,
        )
        typer.echo(format_verdict_summary(res.verdict))
        typer.echo(f"Artifacts: {res.run_dir}")
        for hint in format_verdict_next_steps(res.verdict, config_flag=str(config), run_dir=str(res.run_dir)):
            typer.echo(f"Next: {hint}")
        raise typer.Exit(code=res.verdict.exit_code)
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
        out_path = service.save_baseline_from_run(
            config, name=name, run_id=run_id, output=output
        )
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
        comp, verdict = service.compare_run_to_baseline(config, baseline, candidate)
        typer.echo(format_verdict_summary(verdict))
        typer.echo(
            f"Paired: {comp.paired_count}, Accuracy delta: {comp.accuracy_delta}, "
            f"Regressions: {len(comp.regressions)}"
        )
        for hint in format_verdict_next_steps(verdict, config_flag=str(config)):
            typer.echo(f"Next: {hint}")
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
        pos_summary, verdict, _, pair_warnings = service.positional_compare_project(
            config, profile=profile, profile_a=profile_a, profile_b=profile_b
        )
        for w in pair_warnings:
            typer.echo(f"Warning: {w}")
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
        out = service.regenerate_report(config, run_ref, fmt=fmt, output=output)
        typer.echo(f"Wrote {fmt.casefold()} report: {out}")
    except typer.Exit:
        raise
    except ContextProofError as exc:
        typer.echo(f"Report error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@targets_app.command("discover")
def targets_discover() -> None:
    """Read-only probe of standard loopback target ports (Hermes 8642, Ollama 11434)."""
    from contextproof.targets.hermes_discovery import discover_local_targets

    found = discover_local_targets()
    if not found:
        typer.echo("No local Hermes or Ollama targets detected on loopback defaults.")
        return
    for item in found:
        models_str = f" models={','.join(item.models[:5])}" if item.models else ""
        typer.echo(f"[{item.status}] {item.kind}: {item.url}{models_str}")
        for note in item.notes:
            typer.echo(f"  {note}")


@targets_app.command("hermes-setup-preview")
def hermes_setup_preview(
    port: int = typer.Option(8642, "--port", help="Hermes API server port."),
) -> None:
    """Print non-destructive ~/.hermes/.env instructions without editing any file."""
    import secrets

    from contextproof.targets.hermes_discovery import preview_hermes_env_enable

    sample_key = "cp_hermes_" + secrets.token_urlsafe(16)
    typer.echo(preview_hermes_env_enable(sample_key, port=port))


@app.command()
def ui(
    config: Path | None = typer.Option(None, "--config", "-c", help="Default Config YAML path."),
    port: int = typer.Option(8765, "--port", help="Loopback HTTP port."),
    no_open: bool = typer.Option(False, "--no-open", help="Do not auto-open browser."),
) -> None:
    """Launch the local ContextProof FastAPI + browser UI on 127.0.0.1."""
    from contextproof.api import launch_local_ui

    typer.echo(f"Starting ContextProof local UI on http://127.0.0.1:{port}/ ...")
    launch_local_ui(config_path=config, port=port, open_browser=not no_open)


@suite_app.command("ingest")
def suite_ingest(
    source_dir: Path = typer.Argument(..., help="Directory of .md/.txt/.json documents to ingest."),
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    append: bool = typer.Option(False, "--append/--overwrite", help="Append to existing corpus manifest or overwrite."),
) -> None:
    """Ingest .md/.txt/.json files into corpus/manifest.json for suite drafting and evaluation."""
    from contextproof.authoring import ingest_corpus_directory
    from contextproof.config import load_config

    try:
        cfg = load_config(config)
        base_dir = config.resolve().parent
        manifest_path = base_dir / cfg.suite.corpus_dir / "manifest.json"
        added = ingest_corpus_directory(source_dir, manifest_path, append=append)
        typer.echo(f"Ingested {len(added)} source document(s) into {manifest_path}")
        typer.echo(f"Next: contextproof suite draft -c {config}")
    except ContextProofError as exc:
        typer.echo(f"Suite ingest error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@suite_app.command("draft")
def suite_draft(
    config: Path = typer.Option(Path("contextproof.yaml"), "--config", "-c", help="Config YAML path."),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Output draft JSONL path (defaults to suite.path)."
    ),
    max_cases: int = typer.Option(5, "--max-cases", help="Maximum draft cases to generate from corpus."),
    append: bool = typer.Option(True, "--append/--overwrite", help="Append to existing suite file or overwrite."),
) -> None:
    """Generate unapproved status='draft' test cases from local corpus evidence blocks."""
    from contextproof.authoring import draft_cases_from_corpus
    from contextproof.config import load_config
    from contextproof.corpus import load_source_manifest

    try:
        cfg = load_config(config)
        base_dir = config.resolve().parent
        corpus = load_source_manifest(base_dir / cfg.suite.corpus_dir)
        drafts = draft_cases_from_corpus(corpus, max_cases=max_cases)
        out_path = output if output is not None else (base_dir / cfg.suite.path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = "".join(c.model_dump_json() + "\n" for c in drafts)
        if append and out_path.exists():
            existing = out_path.read_text(encoding="utf-8")
            prefix = "" if not existing or existing.endswith("\n") else "\n"
            out_path.write_text(existing + prefix + payload, encoding="utf-8")
        else:
            out_path.write_text(payload, encoding="utf-8")
        typer.echo(
            f"Generated {len(drafts)} draft test case(s) in {out_path} "
            "(status='draft'; review and run 'contextproof suite approve' before execution)."
        )
    except ContextProofError as exc:
        typer.echo(f"Suite draft error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


@suite_app.command("approve")
def suite_approve(
    suite: Path = typer.Option(..., "--suite", "-s", help="Suite JSONL path."),
    case_id: list[str] | None = typer.Option(None, "--case", help="Specific case_id(s) to approve."),
    reviewer: str = typer.Option("operator", "--reviewer", help="Reviewer identity."),
) -> None:
    """Promote reviewed draft test cases to status='approved' for execution."""
    from contextproof.authoring import approve_suite_cases

    try:
        count = approve_suite_cases(suite, case_ids=case_id or None, reviewer=reviewer)
        typer.echo(f"Approved {count} draft test case(s) in {suite}")
    except ContextProofError as exc:
        typer.echo(f"Suite approve error: {exc}", err=True)
        raise typer.Exit(code=exc.exit_code) from exc


if __name__ == "__main__":
    app()
