# Native Hermes Agent Integration

ContextProof integrates with NousResearch **Hermes Agent** via its API Server (`gateway/platforms/api_server.py`, default `http://127.0.0.1:8642`).

## Enabling Hermes API Server

By default, Hermes disables its HTTP API server (`API_SERVER_ENABLED=false`) and requires `API_SERVER_KEY`. ContextProof never modifies `~/.hermes/.env` automatically. Preview configuration with:

```bash
contextproof targets discover
contextproof targets hermes-setup-preview
```

Add `API_SERVER_ENABLED=true` and `API_SERVER_KEY=...` to `~/.hermes/.env`, then start `hermes gateway`.

## Capability Negotiation & Trace Semantics

- `GET /v1/capabilities` (or `/p/<profile>/v1/capabilities`) detects support for `/v1/runs`, SSE events, approvals, `resolve-unknown`, and session history.
- Live progress streams over `GET /v1/runs/{id}/events` (`: keepalive` every 10s, tool previews capped at 500 chars by Hermes).
- Authoritative grading traces fetch `GET /api/sessions/{session_id}/messages?include_compacted=true&inline_images=false` after terminal status. If Hermes `history_tool_output_max_chars` truncates outputs (`...[N more chars]`), ContextProof marks `trace_completeness: "partial"`.
- Unexpected approvals in CI `deny` policy resolve canonically with `{"choice": "deny"}` and trigger `BLOCK`.
- Owner restarts leaving `status: "unknown"` trigger `POST /v1/runs/{id}/resolve-unknown` and record `ERROR (3)`.

## Curated Suite & Safety Isolation

Run `examples/agent_suite.jsonl` under `hermes.isolation_tier`:
- `container_isolated`: Requires reachable Docker or Podman daemon.
- `workspace_restricted`: Stages isolated temporary workspace fixtures (`workspace_fixtures`, `expected_files`).
- `unsafe_unisolated`: Requires `allow_unsafe_agent: true` and stamps `UNISOLATED_EXECUTION`.
