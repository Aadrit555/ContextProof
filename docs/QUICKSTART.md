# Quickstart

1. Install ContextProof:
   ```bash
   pip install -e ".[dev]"
   ```
2. Validate the bundled 15-case example suite:
   ```bash
   contextproof validate --config examples/contextproof.yaml
   ```
3. Preview the exact request, token estimate, safety margin, and remaining capacity:
   ```bash
   contextproof plan --profile pr-smoke --config examples/contextproof.yaml
   ```
4. Export endpoint environment variables and run:
   ```bash
   export CONTEXTPROOF_BASE_URL=https://api.example.com/v1
   export CONTEXTPROOF_MODEL=your-model
   export CONTEXTPROOF_API_KEY=your-key
   contextproof run --profile pr-smoke --config examples/contextproof.yaml
   ```
5. Save a baseline and run a comparison:
   ```bash
   contextproof baseline save --name main --config examples/contextproof.yaml
   contextproof run --profile pr-smoke --config examples/contextproof.yaml
   ```
6. Resume a partially failed run without rerunning completed variants:
   ```bash
   contextproof run --resume-failed --config examples/contextproof.yaml
   ```

## How Relative Paths Resolve

All relative paths in a ContextProof YAML file (`suite.path`, `suite.corpus_dir`, `application.request_template`, `comparison.baseline_path`, `report.output_dir`) resolve **relative to the configuration file's directory**, not the current working directory.

**Example:** When running `contextproof validate --config examples/contextproof.yaml` from the repository root, the config file lives in `examples/`:
- `suite.path: ./suite.jsonl` resolves to `examples/suite.jsonl`
- `comparison.baseline_path: ../baselines/main.json` resolves to `baselines/main.json`
- `report.output_dir: ../artifacts` resolves to `artifacts/`

If you copy `examples/contextproof.yaml` to the repository root (`./contextproof.yaml`), change `../baselines/main.json` to `./baselines/main.json` and `../artifacts` to `./artifacts`.
