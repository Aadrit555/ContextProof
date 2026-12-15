"""Self-contained static HTML report renderer."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from contextproof.models import (
    AggregatedMetrics,
    ComparisonSummary,
    RunManifest,
    RunPlan,
    VariantResult,
    Verdict,
)


def write_html_report(
    output_path: str | Path,
    manifest: RunManifest,
    plan: RunPlan,
    metrics: AggregatedMetrics,
    verdict: Verdict,
    results: list[VariantResult],
    comparison: ComparisonSummary | None = None,
    warnings: list[str] | None = None,
) -> Path:
    """Render a self-contained static HTML report from canonical run records."""
    templates_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("report.html.j2")
    failures = [
        r
        for r in results
        if r.execution_error is not None or (r.answer_grade is not None and not r.answer_grade.passed)
    ]
    html = template.render(
        manifest=manifest,
        plan=plan,
        metrics=metrics,
        verdict=verdict,
        results=results,
        failures=failures,
        comparison=comparison,
        warnings=warnings or [],
    )
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    return target
