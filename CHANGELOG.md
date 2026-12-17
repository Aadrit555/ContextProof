# Changelog

## 0.2.0 (2026-12-17)

- **Headless Service & Concurrency (`service.py`)**: Extracted unified Python service orchestration shared by `cli.py` and `api.py`; added bounded `experiment.concurrency`, `trials_per_variant` (`pass_at_k_rate`, `flake_rate`), and `ExecutionMode` separation (`context_stress`, `application_eval`, `agent_eval`).
- **Grader, Security & Persistence Hardening**: Enforced full `jsonschema` Draft 2020-12 contract validation, `strict_numeric` disambiguation, `gate.require_evidence_ids`, connect-time SSRF IP pinning (`ValidatingHTTPTransport`), literal secret scrubbing (`SecretRegistry`), SQLite `WAL` mode + `PRAGMA user_version` (`v2`) migrations, and baseline `model_revision`/`endpoint_identity`/`RUNTIME_MODEL_DRIFT` checks.
- **Native Hermes Agent Adapter (`HermesAgentTarget`)**: Implemented `/v1/capabilities` negotiation, `/p/<profile>/` multi-profile routing, `/v1/runs` w/ `Idempotency-Key`, SSE `: keepalive` & preview parser, post-run `/api/sessions/{id}/messages` trace extraction w/ truncation detection, canonical `approval`, `stop`, and `resolve-unknown` recovery, plus `contextproof targets discover` / `hermes-setup-preview`.
- **Loopback Control Plane & UI (`contextproof ui`)**: Added authenticated `127.0.0.1`-only FastAPI service (`contextproof/api.py`) with Origin/Host validation, background run supervision, SSE streaming, OS Keyring storage, and bundled React 19 + Vite workspace (`ui/` -> `contextproof/ui_dist/`).
- **Isolation, Authoring & Cross-OS CI**: Added 3-tier agent workspace staging (`contextproof/execution/isolation.py`), gated draft suite authoring (`contextproof/authoring.py`, `suite approve`), `examples/agent_suite.jsonl`, `GenericAgentHTTPTarget` conformance contract, and multi-OS (`ubuntu`/`windows`/`macos`) GitHub Actions validation.

## 0.1.1 (2026-12-16)

- **Reliability & Retries**: Added bounded retries with exponential backoff on `reader` targets for transient connection failures (`ConnectError`, `RemoteProtocolError`, `ReadError`, `WriteError`, `ConnectTimeout`) while keeping read/write timeouts, 4xx, permanent HTTP errors, and un-idempotent `application` POSTs non-retryable.
- **Token Budget Safety**: Added `model.token_safety_margin` and `model.preflight_warn_utilization`, explicit raw/margin/effective/remaining token capacity reporting in `plan`, `VariantResult`, `AggregatedMetrics`, and HTML reports, while preserving server-reported usage separately.
- **Resume Failed Runs**: Added `contextproof run --resume-failed [--run-id ...]` with compatibility validation, attempt-number continuation, atomic deduplicated `results.jsonl` updates, and verdict recalculation.
- **Security Hardening**: Added hostname and DNS-resolution (`socket.getaddrinfo`) private/loopback/link-local/unspecified/multicast/IPv4-mapped IP validation to `HttpApplicationTarget`.
- **Docs**: Clarified relative path resolution in `QUICKSTART.md` and `CONFIGURATION.md`, documented retry/token/resume behavior, and added GitHub `contextproof-staging` setup checklist in `CI.md`.

## 0.1.0 (2026-12-15)

- Initial frozen V1 release:
  - Typer CLI (`init`, `validate`, `doctor`, `plan`, `run`, `baseline save`, `compare`, `positional-compare`, `report`).
  - Token-aware context builder with 10%/50%/90% evidence placement and neutral/competitive filler.
  - OpenAI-compatible reader adapter and declarative HTTP application adapter.
  - Deterministic answer, format, evidence, and abstention graders.
  - Paired baseline comparison and 0/1/2/3 release gate.
  - Canonical JSON, static HTML, and JUnit XML reporting.
  - 15-case original reference suite across 5 task families.
