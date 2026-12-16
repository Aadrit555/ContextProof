# Configuration Reference

ContextProof uses strict YAML configuration (`extra="forbid"`). Unknown keys fail validation.

## Relative Path Resolution

All relative file and directory paths (`suite.path`, `suite.corpus_dir`, `application.request_template`, `comparison.baseline_path`, `report.output_dir`) resolve **relative to the directory containing the configuration YAML file**, regardless of the caller's working directory. For example, in `examples/contextproof.yaml`, `../baselines/main.json` resolves to `<repo>/baselines/main.json`.

## Sections

- `project`: `name`, `version`
- `suite`: `path` (JSONL suite), `corpus_dir` (directory containing `manifest.json` or source JSON files)
- `model`:
  - `provider`: `openai-compatible`
  - `base_url`, `model`, `model_revision`, `api_key_env`
  - `tokenizer`: `tiktoken:<encoding>` or `hf:<model_or_path>`, `tokenizer_revision`
  - `context_limit`: configured context window in tokens (minimum `512`)
  - `timeout_seconds`: per-request HTTP timeout
  - `max_retries`: bounded retry count (`0`–`10`, default `2`) for transient reader errors
  - `token_safety_margin`: fractional buffer in `[0.0, 0.5]` (default `0.0`) added to estimated input tokens during preflight checks
  - `preflight_warn_utilization`: fraction in `(0.0, 1.0]` (default `0.90`) at which `plan`/`run` emits a near-limit warning
  - `verify_tls`: TLS verification (`true` by default)
  - `generation`: `temperature`, `max_tokens`, `top_p`
- `experiment`: `profile` (`pr-smoke`, `extended`, `rope-yarn`), `lengths` (`(0, 1]`), `positions` (`[0, 1]`), `fillers` (`neutral`, `competitive`), `seed`, `max_cases`
- `application`: `enabled`, `url`, `method`, `request_template`, `answer_json_pointer`, `evidence_ids_json_pointer`, `retrieved_ids_json_pointer`, `accepts_injected_context`, `allowed_hosts`, `allow_private_networks`, `idempotency_key_header`, `allow_post_retry`
- `comparison`: `baseline_path`, `expected_changes` (e.g., `model`, `tokenizer`, `context_limit`, `generation`, `suite`, `corpus`, `target_mode`)
- `gate`: `require_complete_coverage`, `fail_on_critical_case_regression`, `min_answer_accuracy`, `max_accuracy_drop`, `max_evidence_recall_drop`, `max_unsupported_answer_rate`, `per_family_min_accuracy`, `advisory_mode`
- `report`: `output_dir`, `html`, `json`, `junit`, `redact_raw_responses`

## Retry Policy

Retries use bounded exponential backoff (`min(10s, 0.5 * 2^(attempt-1))`, or `Retry-After` capped at `30s`) up to `model.max_retries` (default `2`):
- **Retryable on `reader` targets**: HTTP `429`, transient HTTP `502`/`503`/`504`, `ConnectTimeout` (before request bytes are sent), `ConnectError` (`connection_refused`, `connection_reset`), `RemoteProtocolError` (`server_disconnected`), and transient `ReadError`/`WriteError`.
- **Non-retryable**: read/write `TimeoutException` (ambiguous POST outcome), HTTP `4xx` (except `429`), permanent HTTP errors (invalid URL, unsupported protocol, TLS/redirect errors), and **all `application` POST errors** unless `allow_post_retry: true` or `idempotency_key_header` is set.
- Exhausting retries (for example, repeated server crashes due to OOM) preserves the final `TransportError` and returns `ERROR` (exit code `3`).

## Token Estimates vs. Provider Usage

- When `model.tokenizer` differs from a serving backend's native tokenizer (e.g., `tiktoken:cl100k_base` against Qwen/Gemma/Llama), local estimates can undercount server input tokens by several percent (around ~6.5% in local tests).
- Set `model.token_safety_margin` (e.g., `0.08` or `0.10`) to reserve buffer headroom during preflight without silently shrinking or truncating context.
- Output tokens (`generation.max_tokens`) are reserved once and are not multiplied by `token_safety_margin`.
- Provider-reported `usage` tokens are always stored separately (`server_input_tokens`, `server_output_tokens`) and are never replaced by local estimates.

## Resuming Partially Failed Runs

`contextproof run --resume-failed [--run-id <id_or_path>]` resumes an existing run:
- Verifies that `config_hash`, `suite_hash`, `corpus_hash`, `target_mode`, `model_id`, `tokenizer`, and `context_limit` match the original run (rejecting incompatible configs).
- Skips variants that already completed without `execution_error`, and retries only failed or missing variants.
- Appends new attempts to `attempts.jsonl` with continuing `attempt_number` values, atomically replaces `results.jsonl` without duplicating variants, and recalculates metrics, baseline comparison, verdict, and reports.
- Limitation: `positional_compare` runs are not resumable via `contextproof run --resume-failed`.
