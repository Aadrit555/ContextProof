# Quickstart

1. Install ContextProof:
   ```bash
   pip install -e ".[dev]"
   ```
2. Validate the bundled 15-case example suite:
   ```bash
   contextproof validate --config examples/contextproof.yaml
   ```
3. Preview the exact request and token budget:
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
