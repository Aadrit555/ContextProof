# Changelog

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
