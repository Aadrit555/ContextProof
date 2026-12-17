# ContextProof Change Log

## Release: v0.2.0 (2026-12-17 / 2026-12-18)

### Summary of Verified Actions

1. **V1 Core & Reliability Fixes (`0.1.0` -> `0.1.1`)**
   - Implemented Typer CLI, token-aware context builder (`tiktoken`, optional `transformers`), deterministic typed/evidence/abstention graders, paired comparison, and `PASS`/`BLOCK`/`INCONCLUSIVE`/`ERROR` CI gate.
   - Added bounded reader retries with exponential backoff, configurable `token_safety_margin` & `preflight_warn_utilization`, `contextproof run --resume-failed`, and DNS/IP SSRF protections.

2. **v0.2.0 Service, Control Plane, Hermes & Hardening**
   - Added headless `contextproof/service.py` with bounded `experiment.concurrency` and multi-trial stability metrics (`pass_at_k_rate`, `flake_rate`).
   - Hardened `jsonschema` Draft 2020-12 contract validation, `strict_numeric`, `gate.require_evidence_ids`, `ValidatingHTTPTransport`, `SecretRegistry`, SQLite `v2` schema migrations, and runtime model drift detection.
   - Added native `HermesAgentTarget`, capability negotiation, multi-profile `/p/<profile>/` routing, SSE preview/trace error capture (`trace.notes`), `suite draft`/`approve`, `isolation.py` container command builder, and `contextproof ui` loopback FastAPI + React 19 app.

3. **Website Distribution & Edge API (`frontend/` -> `pascal.aadrit.space`)**
   - Built Tech-Noir / Cinematic-Lab showcase (`frontend/`) with above-the-fold direct downloads (`HeroSection.tsx`), streamed progress/retry/quota UI (`DownloadSection.tsx`), and progressive `#root` links (`index.html`).
   - Deployed Cloudflare Worker (`frontend/worker.js`) exposing `/downloads/*`, `/api/release`, `/api/rate-limit`, `/api/docs` (HTML & JSON), CORS headers, and `60 req/min` token-bucket rate limiting backed by GitHub Release `v0.2.0`.

4. **Real GPU Verification & Audit Cleanup**
   - Executed end-to-end `contextproof validate`, `doctor`, `plan`, `run`, `baseline save`, and `compare` against real local CUDA inference (`Qwen/Qwen2-0.5B` & `Qwen/Qwen2.5-0.5B-Instruct` on `NVIDIA GeForce RTX 3050 A Laptop GPU`, `4094 MiB` VRAM).
   - Updated `report.md`, `change.md`, and `C:\Users\Aadrit\reteall.md` to replace stale/inaccurate claims with verified test, packaging, and GPU run measurements.

### Current Verification State

- `ruff check .`: Passed (`0` errors)
- `pytest -v`: `58/58` passed (mock transport + local ASGI/CLI integration tests)
- Wheel & sdist (`python -m build`): Built `contextproof-0.2.0-py3-none-any.whl` and `contextproof-0.2.0.tar.gz` (published to GitHub Release `v0.2.0`)
- Real local GPU `contextproof` runs (`37` planned requests each): Completed on `Qwen/Qwen2-0.5B` (baseline saved) and `Qwen/Qwen2.5-0.5B-Instruct` (`BLOCK`, exit `1` on regression `SF-002::len=0.85::pos=0.50::fill=neutral` and abstention failures)
