<p align="center">
  <img src="docs/assets/banner.jpg" alt="ContextProof — Test. Diagnose. Ship with Confidence." width="220" />
</p>

# ContextProof

**CI/CD-first long-context evaluation and regression testing for LLM applications.**

ContextProof generates token-aware context variants (controlling length, evidence placement at beginning/middle/end, and neutral vs. competitive filler), calls a real OpenAI-compatible model or HTTP application endpoint, grades outputs deterministically against explicit answer/evidence/abstention contracts, compares candidates against pinned baselines, and returns stable CI verdicts (`PASS` 0, `BLOCK` 1, `INCONCLUSIVE` 2, `ERROR` 3).

## Installation

```bash
pip install .
# Optional Hugging Face AutoTokenizer support:
pip install ".[hf]"
# Development dependencies:
pip install -e ".[dev]"
```

## Quickstart

```bash
contextproof init --dir ./my-eval
contextproof validate --config examples/contextproof.yaml
contextproof plan --profile pr-smoke --config examples/contextproof.yaml
contextproof doctor --config examples/contextproof.yaml
```

Set `CONTEXTPROOF_BASE_URL`, `CONTEXTPROOF_MODEL`, and `CONTEXTPROOF_API_KEY`, then run:

```bash
contextproof run --profile pr-smoke --config examples/contextproof.yaml
contextproof baseline save --name main --config examples/contextproof.yaml
```

## Documentation

- [Quickstart](docs/QUICKSTART.md)
- [Configuration](docs/CONFIGURATION.md)
- [Scoring & Verdicts](docs/SCORING.md)
- [CI Integration](docs/CI.md)
- [RoPE vs. YaRN Comparison](docs/ROPE_YARN.md)
- [Known Limitations](docs/LIMITATIONS.md)
