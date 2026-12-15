# GitHub Actions CI Integration

ContextProof separates CI into two trust levels:

1. **Offline PR Workflow** (`.github/workflows/contextproof-offline.yml`): Runs on every pull request without model secrets. Executes `ruff`, `pytest`, `contextproof validate`, `contextproof plan`, and `python -m build`.
2. **Trusted Live Smoke Workflow** (`.github/workflows/contextproof-live.yml`): Runs on protected `main` pushes or `workflow_dispatch` inside a protected GitHub Environment (`contextproof-staging`) with `CONTEXTPROOF_BASE_URL`, `CONTEXTPROOF_API_KEY`, and `CONTEXTPROOF_MODEL`. Fork PRs never receive live secrets.
