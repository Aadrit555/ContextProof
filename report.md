# ContextProof Evaluation Report

**Tool**: ContextProof v0.2.0 — CI/CD-first long-context evaluation and regression testing  
**Date**: 2026-12-18  
**Python**: 3.14.9 (`.venv`) / 3.11 & 3.12 (GitHub Actions)  
**Platform**: win32 (local + RTX 3050 A 4GB GPU), ubuntu/windows/macos (CI)

---

## 1. Test Execution Summary

- **`pytest -v`**: **58/58 passed** (`tests/unit/` and `tests/integration/`) covering:
  - Config/suite validation, draft approval gate (`suite draft` & `suite approve`), `token_safety_margin`, and preflight utilization warnings.
  - Bounded reader retries, `--resume-failed` recovery, SSRF DNS/connect-time IP pinning, `SecretRegistry`, SQLite `v2` migrations, and `jsonschema` Draft 2020-12 grading.
  - `HermesAgentTarget` capability negotiation, SSE preview/error notes, session transcripts, approval/unknown resolution, and `GenericAgentHTTPTarget` conformance.
  - Loopback FastAPI control plane (`/api/plan`, `/api/runs`, SSE streaming, `/api/credentials`, `/api/runs/{id}/stop`) and bundled `contextproof/ui_dist/`.
- **`ruff check .`**: All checks passed (`0` errors).
- **Packaging**: Built `contextproof-0.2.0-py3-none-any.whl` (`179,610` B) and `contextproof-0.2.0.tar.gz` (`2,815,953` B); published to GitHub Release `v0.2.0`.

---

## 2. Live Local GPU Evaluation (`RTX 3050 A`, `4094 MiB` VRAM)

Executed real OpenAI-compatible HTTP inference against cached HuggingFace weights (`PyTorch 2.11.0+cu128`, `Transformers 5.17.0`, `context_limit: 4096`, `lengths: [0.25, 0.50]`, `token_safety_margin: 0.08`, `max_tokens: 48`):

1. **`contextproof validate` & `doctor --check-endpoint`**: Passed (`15` cases, `18` sources, `HTTP 200` on `/v1/models`).
2. **`contextproof plan --profile pr-smoke`**: `37` planned requests (`36` primary + `1` `no_evidence_control`), raw estimate `103,148` tokens, effective estimate `111,413` tokens (`+8.0%` safety margin), near-limit warning triggered at `94.0%` worst-case utilization.
3. **`Qwen/Qwen2-0.5B` Baseline (`run-20261217-192650-84078c`)**:
   - Coverage: `36/36` (`100%`, `0` errors); Accuracy: `5/30` (`16.7%`); Single-Fact: `5/6` (`83.3%`); Multi-Hop/Revision: `0/12`, `0/12`; Abstention: `0/6` (`100%` unsupported).
   - Position accuracy (`0.10` / `0.50` / `0.90`): `16.7%` / `8.3%` / `16.7%`.
   - Tokens (`36` primary): `tiktoken` estimated `101,076` vs server actual `105,867` (`+4.74%` undercount absorbed cleanly within the `8.0%` safety margin).
   - Latency: p50 `5,954.49 ms`, p95 `7,201.62 ms`. Saved as `main` baseline.
4. **`Qwen/Qwen2.5-0.5B-Instruct` Candidate (`run-20261217-193106-833793`)**:
   - Coverage: `36/36` (`100%`, `0` errors); Accuracy: `5/30` (`16.7%`); Format Validity: `29/36` (`80.6%`); p50 `5,716.46 ms`, p95 `7,097.58 ms`.
   - Paired comparison detected critical regression on `SF-002::len=0.85::pos=0.50::fill=neutral`; gate returned **`BLOCK` (exit code `1`)**.

---

## 3. Edge Showcase Deployment (`https://pascal.aadrit.space/`)

- Cloudflare Worker (`pascal-contextproof`) serves React 19 UI + `/downloads/*` direct binary artifacts + `/api/release`, `/api/rate-limit`, and `/api/docs` (HTML & JSON) with CORS headers and `60 req/min` token-bucket rate limiting.
