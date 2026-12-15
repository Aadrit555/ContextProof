# ContextProof Evaluation Report

**Tool**: ContextProof v0.1.0 — CI/CD-first long-context evaluation and regression testing  
**Date**: 2026-12-15  
**Python**: 3.14.9 (`.venv`) / 3.11 & 3.12 (GitHub Actions)  
**Platform**: win32 (local), ubuntu-latest (CI)

---

## 1. Test Execution Summary

### 1.1 Unit Tests (`tests/unit/`)
- **Total**: 11 tests
- **Passed**: 11 (100%)
- **Failed**: 0

Covered:
- `test_config_and_suite.py`: example config/suite validation, strict env resolution, unknown key rejection, unknown source rejection.
- `test_context_builder.py`: 0.10/0.50/0.90 evidence placement, `neutral`/`competitive` filler profiles, `no_evidence_control`, preflight budget failure.
- `test_graders.py`: typed answer contracts (`integer`, `decimal`, `date`, `enum`, `set`, `json_schema`), evidence set grading (`unavailable` vs precision/recall/exact-set), abstention grading.
- `test_gate_and_comparison.py`: `PASS` (exit 0), `BLOCK` (exit 1), `INCONCLUSIVE` (exit 2), `ERROR` (exit 3).

### 1.2 Integration Tests (`tests/integration/test_end_to_end.py`)
- **Total**: 3 tests
- **Passed**: 3 (100%)
- **Failed**: 0

Covered:
- `test_end_to_end_reader_mock_transport_and_reports`: `pr-smoke` plan (37 planned variants = 36 primary + 1 `no_evidence_control`), simulated 429 retry, deterministic grading, `PASS` verdict, JSON/HTML/JUnit XML generation, and deliberate regression `BLOCK` (exit 1).
- `test_http_application_target_extracts_evidence`: declarative JSON-pointer answer and evidence ID extraction.
- `test_cli_init_validate_plan_doctor`: CLI end-to-end verification (`init`, `validate`, `plan`, `doctor`).

### 1.3 CI & Static Checks
- `ruff check .`: All checks passed.
- `uv build`: Built `dist/contextproof-0.1.0.tar.gz` and `dist/contextproof-0.1.0-py3-none-any.whl`.
- GitHub Actions (`ContextProof offline checks`, run `49605220491`): `success` on Python 3.11 and 3.12.

---

## 2. Historical Issue Resolved

An earlier commit returned `INCONCLUSIVE` on `test_end_to_end_reader_mock_transport_and_reports` because `aggregate_metrics` excluded `MH-003::no_evidence_control` from `primary` (36) while keeping it in `total_planned` (37), yielding `coverage_ratio = 36/37 < 1.0`. Commit `7e58e66` fixed `aggregate_metrics` to compute `effective_planned = total_planned - diagnostic_controls`, and `junit.py` marks diagnostic controls as `<skipped>`.

---

## 3. Live LLM & Positional (RoPE vs. YaRN) Verification Status

- **Live Reader Endpoint**: Not yet run (no `CONTEXTPROOF_BASE_URL` / `CONTEXTPROOF_MODEL` / `CONTEXTPROOF_API_KEY` configured in this environment).
- **Live Application Endpoint**: Not yet run.
- **Live RoPE vs. YaRN Paired Comparison**: Not yet run (requires two live endpoints configured with native RoPE and YaRN scaling).

No synthetic mock-transport outputs are reported as empirical LLM or RoPE/YaRN findings.

---

## 4. Next Steps for Live Qualification

1. Configure `CONTEXTPROOF_BASE_URL`, `CONTEXTPROOF_MODEL`, and `CONTEXTPROOF_API_KEY`.
2. Run `contextproof doctor --check-endpoint --config examples/contextproof.yaml`.
3. Run `contextproof run --profile pr-smoke --config examples/contextproof.yaml`.
4. Pin a baseline with `contextproof baseline save --name main`.
5. Configure `positional_profiles` for native RoPE and YaRN endpoints and run `contextproof positional-compare --profile rope-yarn`.
