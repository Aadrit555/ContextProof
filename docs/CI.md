# GitHub Actions CI Integration

ContextProof separates CI into two trust levels:

1. **Offline PR Workflow** (`.github/workflows/contextproof-offline.yml`): Runs on every pull request and `main` push without model secrets. Executes `ruff`, `pytest`, `contextproof validate`, `contextproof plan`, and `python -m build`.
2. **Trusted Live Smoke Workflow** (`.github/workflows/contextproof-live.yml`): Runs via `workflow_dispatch` or on `main` pushes when `vars.CONTEXTPROOF_MODEL` is non-empty, targeting the protected `contextproof-staging` environment. Fork PRs never receive live secrets.

## Configuring Live Smoke in GitHub

To enable automatic `main` and manual `workflow_dispatch` live runs:
1. Create or open GitHub Environment `contextproof-staging` (Settings → Environments → `contextproof-staging`).
2. Add Environment Secrets:
   - `CONTEXTPROOF_BASE_URL` (OpenAI-compatible staging endpoint URL)
   - `CONTEXTPROOF_API_KEY` (endpoint token)
3. Add Repository or Environment Variable:
   - `CONTEXTPROOF_MODEL` (target model name, e.g., `qwen2.5:3b`)
4. Trigger **ContextProof live smoke** via Actions → `workflow_dispatch` or push to `main`.
