 """JUnit XML report generator from canonical VariantResult records."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from contextproof.models import RunManifest, VariantResult, Verdict


def write_junit_report(
    output_path: str | Path,
    manifest: RunManifest,
    results: list[VariantResult],
    verdict: Verdict,
) -> Path:
    """Serialize canonical VariantResult outcomes into JUnit XML."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    failures = 0
    errors = 0
    total_time = 0.0

    suite = ET.Element(
        "testsuite",
        name=f"contextproof.{manifest.run_id}",
        tests=str(len(results)),
    )

    for res in results:
        elapsed_sec = (res.latency_ms or 0.0) / 1000.0
        total_time += elapsed_sec
        tc = ET.SubElement(
            suite,
            "testcase",
            classname=f"contextproof.{res.task_family.value}",
            name=res.variant_key,
            time=f"{elapsed_sec:.3f}",
        )
        if res.execution_error is not None:
            errors += 1
            err_el = ET.SubElement(tc, "error", message=res.execution_error)
            err_el.text = res.execution_error
        elif res.is_no_evidence_control:
            ET.SubElement(tc, "skipped", message="diagnostic no-evidence control")
        elif res.answer_grade is not None and not res.answer_grade.passed:
            failures += 1
            msg = (
                f"reason={res.answer_grade.reason}; "
                f"expected={res.answer_grade.normalized_expected}; "
                f"actual={res.answer_grade.normalized_actual}"
            )
            fail_el = ET.SubElement(tc, "failure", message=msg)
            fail_el.text = msg

    suite.set("failures", str(failures))
    suite.set("errors", str(errors))
    suite.set("time", f"{total_time:.3f}")
    props = ET.SubElement(suite, "properties")
    ET.SubElement(props, "property", name="verdict", value=verdict.status.value)
    ET.SubElement(props, "property", name="exit_code", value=str(verdict.exit_code))
    ET.SubElement(props, "property", name="model_id", value=manifest.model_id)

    tree = ET.ElementTree(suite)
    ET.indent(tree, space="  ")
    tree.write(target, encoding="utf-8", xml_declaration=True)
    return target
