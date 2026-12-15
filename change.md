# ContextProof Change Log

## Session: 2026-12-15

### Summary of Verified Actions

1. **V1 Package & Core Implementation** (`ce53bd3`..`5d3d91c`)
   - Implemented `contextproof` CLI (`init`, `validate`, `doctor`, `plan`, `run`, `baseline save`, `compare`, `positional-compare`, `report`).
   - Built token-aware context builder (`tiktoken`, optional `transformers`), 0.10/0.50/0.90 evidence placement, and `neutral`/`competitive` filler.
   - Built `OpenAICompatibleTarget`, `HttpApplicationTarget`, bounded retry policy, and SQLite/artifact `RunStore`.
   - Built deterministic answer, format, evidence, and abstention graders, paired baseline comparison, and `PASS`/`BLOCK`/`INCONCLUSIVE`/`ERROR` gate (exit codes 0/1/2/3).
   - Authored 15-case original suite across 5 task families (`examples/suite.jsonl`, `examples/corpus/manifest.json`), docs, and GitHub Actions workflows.

2. **GitHub Repository & CI Fixes** (`cca4d51`..`a4a9397`)
   - Created `https://github.com/Aadrit555/ContextProof` and pushed `main`.
   - `7e58e66`: Fixed `effective_planned` in `contextproof/evaluation/metrics.py` so diagnostic `no_evidence_control` variants do not lower primary `coverage_ratio`.
   - `bcde666`: Skipped strict env check on `CONTEXTPROOF_APP_URL` when `application.enabled` is `false`.
   - `a4a9397`: Restricted `.github/workflows/contextproof-live.yml` to `workflow_dispatch`.
   - Verified `ContextProof offline checks` (run `49605220491`) passed on Python 3.11 and 3.12.

3. **Report & Changelog Correction**
   - Updated `report.md` and `change.md` to remove stale `INCONCLUSIVE` misdiagnosis, duplicate file tables, and synthetic mock-transport RoPE/YaRN/5-model claims.

### Current Verification State

- `ruff check .`: Passed
- `pytest -v`: 14/14 passed (11 unit, 3 integration; mock HTTP transport)
- `contextproof validate --config examples/contextproof.yaml`: Valid (15 cases, 18 sources)
- `contextproof plan --profile pr-smoke --config examples/contextproof.yaml`: 37 planned requests
- Live LLM / Application / RoPE-vs-YaRN endpoints: Not yet executed (pending endpoint credentials)
