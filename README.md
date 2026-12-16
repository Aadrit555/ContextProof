<div align="center">

<img src="docs/assets/banner.jpg" alt="ContextProof — Test. Diagnose. Ship with Confidence." width="320" />

# ContextProof

**CI/CD-first long-context evaluation and regression gating for LLM applications.**

[![Live Showcase](https://img.shields.io/badge/Live-pascal.aadrit.space-FF0000?style=flat-square)](https://pascal.aadrit.space)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-0C0C0C?style=flat-square)](pyproject.toml)
[![Lint: Ruff](https://img.shields.io/badge/Lint-Ruff-0C0C0C?style=flat-square)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0C0C0C?style=flat-square)](LICENSE)

[Quickstart](#quickstart) · [Architecture](#architecture) · [Verified Results](#verified-results) · [CI Exit Codes](#ci-exit-codes) · [Docs](#documentation)

</div>

---

## Why ContextProof

Long context windows do not guarantee reliable answers. Evidence buried mid-prompt can be missed, competitive distractors can steer generation toward stale facts, and unanswerable prompts can trigger confident hallucinations.

ContextProof tests models and HTTP applications under controlled pressure:

- **Token-counted context variants** varying prompt fill length (`0.10`–`0.95`), evidence depth (`10%` beginning / `50%` middle / `90%` end), and neutral vs. competitive filler.
- **Deterministic contract graders** checking exact/typed answers, JSON schemas, required evidence citations, and abstentions—zero LLM-judge drift.
- **Strict error-vs-regression separation** returning machine-readable verdicts so server crashes or OOM kills never masquerade as model quality scores.
- **Production hardening**: bounded transient reader retries, configurable `token_safety_margin` + preflight utilization alerts, crash-safe `--resume-failed`, and DNS/private-IP validation on HTTP targets.

---

## Architecture

```text
  Suite (.jsonl) + Corpus (manifest.json)
        │
        ▼  build_run_plan() [0 inference cost, cached BPE]
  Controlled Variant Matrix  (lengths × positions × filler + no-evidence controls)
        │
        ▼  execute_plan() [bounded reader retries / SSRF-guarded HTTP app target]
  Deterministic Graders      (typed answer · JSON schema · evidence recall · abstention)
        │
        ▼  evaluate_policy() [paired delta vs. pinned baseline]
  Verdict: PASS (0) · BLOCK (1) · INCONCLUSIVE (2) · ERROR (3)
```

---

## Quickstart

### Install

```bash
# Fast install with uv
uv pip install .

# Or standard pip
pip install .

# Optional Hugging Face AutoTokenizer / local dev tools
pip install ".[hf,dev]"
```

### Validate & Plan (Zero Inference Spend)

```bash
contextproof validate --config examples/contextproof.yaml
contextproof doctor --config examples/contextproof.yaml
contextproof plan --profile pr-smoke --config examples/contextproof.yaml
```

> **Path resolution**: Relative paths inside YAML configs resolve relative to the config file's directory (`../baselines/main.json` inside `examples/contextproof.yaml` maps to `baselines/main.json`).

### Run, Pin Baseline & Recover Failures

Set your OpenAI-compatible or HTTP application endpoint (`CONTEXTPROOF_BASE_URL`, `CONTEXTPROOF_MODEL`, `CONTEXTPROOF_API_KEY`):

```bash
# Run candidate profile against real endpoint
contextproof run --profile pr-smoke --config examples/contextproof.yaml

# Resume only failed variants after an endpoint interruption
contextproof run --resume-failed --config examples/contextproof.yaml

# Pin verified baseline & compare future candidates
contextproof baseline save --name main --config examples/contextproof.yaml
contextproof compare --baseline baselines/main.json --config examples/contextproof.yaml

# Compare positional scaling (e.g. RoPE vs. YaRN profiles)
contextproof positional-compare --profile-a rope --profile-b yarn --config examples/contextproof.yaml
```

---

## Verified Results

### 1. Local Qualification & Offline CI Suite

| Check | Command | Observed Output |
|---|---|---|
| Static Lint | `ruff check .` | `All checks passed!` |
| Full Test Suite | `pytest -v` | `37 passed` (unit + integration, cached BPE tokenization) |
| Config Validation | `contextproof validate --config examples/contextproof.yaml` | `15 cases, 18 sources, tokenizer=tiktoken:cl100k_base` |
| Dry-Run Planner | `contextproof plan --profile pr-smoke --config examples/contextproof.yaml` | `37 requests`, `402,732` raw input tokens (`2,339` min remaining @ `16,384` limit) |
| Web Showcase | `npm run build` (`frontend/`) | Deployed to [`pascal.aadrit.space`](https://pascal.aadrit.space) (`HTTP 200`) |

### 2. Local LLM Qualification Runs (Ollama `0.32.15`, `pr-smoke` 37-Request Matrix)

Measured against real local inference (`context_limit: 3800`, 6 priority cases × 2 lengths × 3 positions + 1 control, temperature `0`):

| Run | Model / Scenario | Verdict (Exit) | Accuracy | Format | Abstention | Unsupported | Latency (p50 / p95) |
|---|---|---|---|---|---|---|---|
| 1 | `phi4-mini` (kernel OOM mid-run) | `ERROR` (`3`) | `n/a` (refused partial grade) | — | — | — | `14/37` transport errors (`61%` cov) |
| 2 | `gemma3:1b` (unpinned baseline) | `INCONCLUSIVE` (`2`) | `0.20` | `0.83` | `1.00` | `0.00` | `393 / 737 ms` |
| 3 | `qwen3.5:2b` vs. `gemma3:1b` | `BLOCK` (`1`) | `0.00` (`Δ -0.20`) | `0.00` | `0.00` | `1.00` | `4540 / 5118 ms` (`12` regressions) |
| 4 | `gemma3:1b` vs. own baseline | `PASS` (`0`) | `0.20` (`Δ 0.00`) | `0.83` | `1.00` | `0.00` | Bit-identical (`paired_count: 36`) |

> **Key empirical finding**: Local `cl100k_base` estimates (`88,839` tokens) undercounted model-native server counts (`90,522–94,602` tokens) by up to **~6.5%**. Setting `token_safety_margin: 0.08` prevents silent context-window overflows near serving boundaries.

---

## CI Exit Codes

| Verdict | Exit Code | Meaning |
|---|---|---|
| `PASS` | `0` | Complete coverage, compatible baseline, all gate thresholds met |
| `BLOCK` | `1` | Accuracy, evidence recall, abstention, format, or critical case regressed |
| `INCONCLUSIVE` | `2` | Incomplete coverage or missing / incompatible baseline |
| `ERROR` | `3` | Transport failure, OOM crash, or runtime error prevented evaluation |

Every run writes auditable artifacts: `results.jsonl`, `attempts.jsonl`, `summary.json`, `report.html`, `junit.xml`, and `contextproof.db`.

---

## Documentation

- [Quickstart Guide](docs/QUICKSTART.md) — First evaluation run, resume recovery, and baseline paths
- [Configuration Reference](docs/CONFIGURATION.md) — Profiles, retry bounds, `token_safety_margin`, and HTTP target options
- [Scoring & Verdicts](docs/SCORING.md) — Contract types, paired deltas, and gate thresholds
- [CI Integration](docs/CI.md) — GitHub Actions offline PR gate vs. protected live smoke workflow
- [RoPE vs. YaRN Comparison](docs/ROPE_YARN.md) — Positional degradation testing methodology
- [Known Limitations](docs/LIMITATIONS.md) — Tokenizer approximation bounds and endpoint constraints
