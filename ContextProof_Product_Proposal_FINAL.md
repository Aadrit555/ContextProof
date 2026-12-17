# ContextProof — Technical Product & Engineering Specification (FINAL)

**Document Version:** 2.0 (Post-Audit Revision)  
**Date:** 17 December 2026  
**Codebase Baseline:** `https://github.com/Aadrit555/ContextProof` (`v0.1.0` / `CHANGELOG v0.1.1`, `HEAD: 38c9dbb`)  
**Live Project Showcase:** `https://pascal.aadrit.space/`  

> **Implementation Status Legend:**  
> - `[IMPLEMENTED v0.1.x]` — Verified present in repository `HEAD: 38c9dbb`.  
> - `[HARDENING Phase 1]` — Required bugfix/hardening to existing engine before UI/agent expansion.  
> - `[PROPOSED Phase N]` — New capability specified by this document, not yet implemented in code.  

---

## Table of Contents

1. [Product Definition & Non-Goals](#1-product-definition--non-goals)
2. [Product Principles & Market Positioning](#2-product-principles--market-positioning)
3. [Complete User Journey & Progressive-Disclosure UX](#3-complete-user-journey--progressive-disclosure-ux)
4. [Functional Feature Specifications](#4-functional-feature-specifications)
5. [Native Hermes Agent Integration Specification](#5-native-hermes-agent-integration-specification)
6. [Target Architecture](#6-target-architecture)
7. [Evaluation Methodology & 18-Dimension Matrix](#7-evaluation-methodology--18-dimension-matrix)
8. [Security, Privacy & Execution Control](#8-security-privacy--execution-control)
9. [Cross-Platform Delivery Strategy](#9-cross-platform-delivery-strategy)
10. [Dependency-Driven Roadmap & Acceptance Criteria](#10-dependency-driven-roadmap--acceptance-criteria)
11. [Verified Primary References](#11-verified-primary-references)

---

## 1. Product Definition & Non-Goals

### 1.1 What ContextProof Is

ContextProof is a **local-first, deterministic regression-gating platform** for language models, retrieval-augmented generation (RAG) HTTP applications, and tool-executing AI agents.

ContextProof tests whether an AI system maintains its behavioral contract under controlled pressure—varying context length, evidence depth, competitive distractors, unanswerable edge cases, multi-turn conversation continuity, and observable tool execution—compares candidate runs against compatible pinned baselines, and emits unambiguous machine-readable release verdicts:

- `PASS` (`0`) — Complete coverage, compatible baseline, all thresholds satisfied.
- `BLOCK` (`1`) — Measurable regression, contract breach, hallucination on unanswerable probe, or policy violation.
- `INCONCLUSIVE` (`2`) — Incomplete coverage, truncated/unobservable evidence where required, missing baseline, or incompatible baseline.
- `ERROR` (`3`) — Infrastructure crash, transport exhaustion, security block, or runtime error (never disguised as model quality).

### 1.2 Who Uses It

1. **AI & ML Engineers** comparing models, RoPE/YaRN context extensions, quantizations, system prompts, and chunking budgets against reproducible baselines.
2. **Application & RAG Developers** validating end-to-end HTTP endpoints (`context`, retrieval IDs, citations, refusal contracts) prior to merge.
3. **Agent Developers** (starting with **Hermes Agent**) testing tool selection, argument schemas, approval behavior, multi-turn session retention, and runtime stability using observable execution traces.
4. **Platform & Release Teams** enforcing fast offline PR validation and credential-isolated staging regression gates in CI/CD.

### 1.3 What ContextProof Deliberately Does Not Do

- **Not a generic chat frontend or replacement for Hermes UI/TUI/Desktop.**
- **Not a production observability / APM tracing backend** (no always-on OpenTelemetry ingestion, production uptime alerting, or telemetry retention lakes).
- **Not a model-hosting server or agent orchestration runtime.**
- **Not an LLM-as-a-judge-first evaluation framework.** Deterministic assertions remain mandatory for CI gating; any future optional rubric scorer (`Phase 4+`) must be segregated as non-blocking advisory telemetry with explicit judge provenance.
- **Not a mind reader of private internal state.** ContextProof never claims to score unexposed chain-of-thought, internal attention patterns, or inaccessible agent memory stores.

---

## 2. Product Principles & Market Positioning

| Principle | Engineering Mandate |
|---|---|
| **One Truthful Engine (`service.py`)** | `[HARDENING Phase 1]` Extract headless planning, execution, grading, baseline, and gate orchestration out of `cli.py` into `contextproof/service.py`. CLI (`typer`) and local FastAPI UI API must invoke identical functions. |
| **Separate Modes, Shared Gate** | Three explicit execution modes (`context_stress`, `application_eval`, `agent_eval`) share one manifest, artifact store, baseline engine, and `0/1/2/3` policy evaluator without forcing multi-turn agent tasks through fixed `BuiltContext` filler. |
| **Real Execution Only** | Never emit synthetic scores or mark retried crashes `PASS`. Preflight token budgets (`plan`) are explicitly labeled zero-spend estimates. |
| **Minimal Effort Without Hidden Risk** | Read-only target probing and progressive defaults reduce setup friction, while credential writes, external data egress, un-sandboxed agent execution, and AI-drafted test promotion require explicit confirmation. |
| **Honest Provenance** | Every metric separates `declared`, `locally_verified`, `endpoint_reported`, and `runtime_instrumented` values. Unobservable metrics report `unavailable` with cause, never fabricated `0.0`. |

### 2.1 Defensible Differentiator vs. Existing Ecosystem

| Capability | Promptfoo | DeepEval | Inspect AI | Ragas | ContextProof (Target) |
|---|---|---|---|---|---|
| Token-counted `10/50/90%` needle depth + distractor matrix | Partial (manual YAML) | Partial | Solver-coded | No | **Native core (`[IMPLEMENTED]`)** |
| Hard separation of `ERROR (3)` / `INCONCLUSIVE (2)` vs. `BLOCK (1)` | Non-zero CI exit | Pytest pass/fail | Eval logs | Metric dict | **Strict 4-verdict state machine (`[IMPLEMENTED]`)** |
| Local-first browser control plane + CLI/YAML 1:1 parity | Web viewer (`npx`) | Hosted SaaS | Log viewer | None | **Local loopback UI + CLI (`[PROPOSED Phase 1]`)** |
| Native Hermes `/v1/runs`, SSE progress + `/api/sessions` audit | Generic OpenAI | Custom wrapper | Custom solver | None | **Capability-negotiated adapter (`[PROPOSED Phase 2]`)** |
| Multi-trial `pass^k` repeatability + preflight `token_safety_margin` | Caching | Basic repeat | Epochs | `RunConfig` | **Safety margin (`[IMPLEMENTED]`) + Flake gate (`[PROPOSED Phase 1]`)** |

---

## 3. Complete User Journey & Progressive-Disclosure UX

Every workflow supports **Beginner Mode** (guided 3-step UI) and **Expert Mode** (full YAML/JSON editor + CLI export). Running the UI (`contextproof ui`) is strictly optional; CLI and CI require no browser.

1. **Launch (`contextproof ui`):** Starts loopback FastAPI (`127.0.0.1:<ephemeral-or-8765>`) with a single-use launch nonce in the opened browser URL fragment (`#token=...`).
2. **Read-Only Environment Discovery (`< 1s` budget):** Probes strictly explicit loopback ports (`127.0.0.1:11434/api/tags` for Ollama, `127.0.0.1:8642/v1/health` for Hermes API Server) and reads `$CONTEXTPROOF_*` env metadata without touching secret files or scanning subnets.
3. **Target Connection & Credential Entry:**
   - User picks a discovered target, loads a workspace `contextproof.yaml`, or enters a custom endpoint.
   - If Hermes is installed locally (`~/.hermes/` detected read-only) with `API_SERVER_ENABLED != true`, UI displays copy-pasteable setup commands or offers an explicit **Setup Preview** showing the exact diff to `~/.hermes/.env` (creating a `.bak` backup, binding `127.0.0.1`, requesting user-supplied/generated `API_SERVER_KEY`, requiring explicit user confirmation + running `hermes gateway`).
   - API keys are stored in OS Keyring (`keyring`) or session environment variables—never written into `contextproof.yaml`, React storage, or reports.
4. **Choose Evaluation Objective (4 Clear Presets):**
   - *Document QA & Long Context* (`context_stress` preset: lengths `[0.50, 0.85]`, depths `[0.10, 0.50, 0.90]`, neutral/competitive filler).
   - *RAG Application Endpoint* (`application_eval` preset: HTTP template, pointer extraction, evidence grounding).
   - *Hermes Agent Tool & Session Reliability* (`agent_eval` preset: curated tool/session/approval contracts under isolated workspace profile).
   - *Custom YAML / Matrix* (unconstrained config editor).
5. **1-Screen Preflight Summary:** Displays execution mode, planned requests, trials/variant, raw + safety-margined input tokens, server context limit, remaining headroom, target capabilities, isolation tier, and **exact CLI equivalent** (`contextproof plan` parity).
6. **Live Execution & Monitor:** Streams per-variant progress, attempts, retries, active Hermes SSE tool badges, elapsed time, and `Stop` button cleanly via backend task queue. Closing the browser tab leaves background execution running cleanly (unless server terminates).
7. **Failure Investigation & Baseline Action:** Leads with verdict badge (`0/1/2/3`), paired regressions vs. pinned baseline, normalized actual vs. expected answer, retrieved/returned evidence sets, Hermes chronological session transcript, and 1-click **Pin as Baseline** or **Export CI Workflow**.

---

## 4. Functional Feature Specifications

### 4.1 Core Engine Service & Parity Layer (`[HARDENING Phase 1]`)

- **Purpose:** Guarantee identical validation, planning, execution, grading, comparison, and verdict logic across CLI, Local UI, and CI.
- **Inputs:** Config YAML path or structured `ContextProofConfig` payload, resolved secret dictionary (in-memory only), optional `profile` / `run_id` / `baseline`.
- **Outputs:** Deterministic `RunPlan`, `RunManifest`, `VariantResult` stream, `AggregatedMetrics`, `ComparisonSummary`, `Verdict`.
- **Backend Responsibilities:** Eliminate CLI business logic from `contextproof/cli.py`; enforce SQLite `WAL` mode, `busy_timeout=5000`, `PRAGMA user_version` forward migrations, and per-run directory advisory locks (`run.lock`) replacing global `latest.json` overwrite dependencies.
- **Failure Conditions:** Invalid config (`ConfigError`), locked DB past timeout (`StorageError`), incompatible resume hashes.
- **Acceptance Criteria:** Executing any bundled `examples/` profile via CLI (`contextproof run`) vs. calling `service.execute_run()` directly produces byte-equivalent `metrics.json`, `comparison.json`, and `verdict.json` (excluding timestamps and UUID `run_id`s).

### 4.2 Target Management (`[IMPLEMENTED v0.1.x]` + `[PROPOSED Phase 1–2]`)

- **Target Types:**
  - `reader` (`OpenAICompatibleTarget` — `[IMPLEMENTED v0.1.x]`): `POST /v1/chat/completions`, bounded retries on transient connect/disconnect errors, usage token capture.
  - `application` (`HttpApplicationTarget` — `[IMPLEMENTED v0.1.x]` + `[HARDENING Phase 1]`): configurable HTTP requests with RFC 6901 JSON pointers (`/answer`, `/sources`, `/retrieved`). **Hardening required:** add configurable auth `headers` map (`${ENV}`-resolved, redacted on disk), replace raw `str.replace()` template interpolation with recursive JSON AST templating, add connect-time IP pinning against DNS rebinding.
  - `hermes_agent` (`HermesAgentTarget` — `[PROPOSED Phase 2]`): capability-negotiated client targeting Hermes HTTP+SSE API Server (Section 5).
- **SSRF Protection (`[HARDENING Phase 1]`):** Both `reader` and `application` targets enforce connect-time non-private/non-metadata IP verification via socket hook unless `allow_private_networks: true` (default `true` only when explicitly targeting confirmed loopback services like `127.0.0.1:8642` / `11434`).

### 4.3 Evaluation Modes & Context Variant Generator (`[IMPLEMENTED v0.1.x]` + `[PROPOSED Phase 3]`)

- **`context_stress` (`[IMPLEMENTED v0.1.x]`):** Varies length ratios `(0, 1]`, positions `[0, 1]`, neutral/competitive fillers, and no-evidence controls using cached `tiktoken` or `hf` tokenizers + `token_safety_margin`.
- **`application_eval` (`[IMPLEMENTED v0.1.x]`):** Sends suite cases to RAG/app endpoints with optional context injection (`accepts_injected_context: true`) or standalone query probes.
- **`agent_eval` (`[PROPOSED Phase 3]`):** Executes multi-step task cases against `HermesAgentTarget` with fixture workspaces, session IDs, declared tool policy (`allowed_tools`, `forbidden_tools`, `expected_tool_calls`, `max_turns`), multi-turn follow-up sequences, and workspace post-condition checks—**without** forcing artificial corpus filler into `BuiltContext`.

### 4.4 Deterministic Grading Upgrades & Stochastic Repeatability (`[HARDENING Phase 1]`)

- **Purpose:** Close critical false-`PASS` gaps in `v0.1.x` and handle LLM/agent non-determinism honestly in CI.
- **Required Upgrades:**
  1. **Full JSON Schema Validation:** Validate `AnswerContractType.JSON_SCHEMA` with a strict JSON Schema Draft 2020-12 validator (`jsonschema`) covering types, nested properties, arrays, enums, ranges, and `additionalProperties`, not top-level `required` keys alone.
  2. **Unambiguous Numeric Extraction:** Replace first-regex `_NUMBER_RE` match on prose with strict extraction: pass if response matches normalized standalone number / explicit `Answer:` line / terminal numeric value; reject contradictory multi-number strings (`strict_numeric` option).
  3. **RAG Grounding Enforcement:** Add `gate.require_evidence_ids` option so RAG suites fail `INCONCLUSIVE` (`EVIDENCE_UNAVAILABLE`) instead of silently passing when an application omits citations.
  4. **Agent Side-Effect Policy Grading:** Verify observed tool-call ledger (`allowed_tools` / `forbidden_tools` / `argument_schema` / post-run workspace assertions) BEFORE declaring task `PASS`. Any forbidden tool invocation or unexpected denied-approval halt fails the trial even if final answer text matches.
  5. **Repeated Trials (`trials_per_variant`):** Allow `k >= 1` trials per variant with explicit aggregation (`pass_at_k`, `pass_all_k`, majority threshold, variance metrics) so stochastic single-shot agent blips are distinguished from true regressions.

### 4.5 Execution, Retries, Cancellation & Recovery (`[IMPLEMENTED v0.1.x]` + `[PROPOSED Phase 1–2]`)

- **Bounded Concurrency (`[PROPOSED Phase 1]`):** Configurable `experiment.concurrency` (`1..16`, default `1` for Ollama/local single-GPU stability, `4` opt-in for hosted APIs), bounded against Hermes `429 Too many concurrent runs`.
- **Retries (`[IMPLEMENTED v0.1.x]` + `[PROPOSED Phase 2]`):** Reader retries connect/reset/EOF/429/502-504 transiently up to `max_retries`. Hermes `/v1/runs` MUST send a deterministic `Idempotency-Key` (`cp:<run_id>:<variant_key>:<trial>:<admission_idx>`) and treat HTTP `409 idempotency_key_conflict` as a hard non-retryable failure (`ERROR`).
- **Cancellation & Reconnect (`[PROPOSED Phase 1]`):** `POST /api/runs/{run_id}/stop` transitions local state to `stopping`, dispatches remote `POST /v1/runs/{id}/stop` for active Hermes tasks, polls settlement until `cancelled`/`completed`/`failed`, and flushes partial results atomically. If FastAPI shuts down mid-run, startup recovery marks abandoned `running` DB rows as `interrupted`, preserving completed results for `--resume-failed`.
- **Resumability (`[IMPLEMENTED v0.1.x]` + `[HARDENING Phase 1]`):** Extend `--resume-failed` safely to all plan-backed modes (including `positional-compare`), gating strictly on `config_hash`, `suite_hash`, `corpus_hash`, `model_id`, `model_revision`, `endpoint_identity`, `served_runtime`, `tokenizer`, and `context_limit`.

### 4.6 Baselines & Drift Detection (`[IMPLEMENTED v0.1.x]` + `[HARDENING Phase 1]`)

- Extend `BaselineArtifact` & `check_compatibility()` (`contextproof/comparison/baseline.py`) to verify `model_revision`, `endpoint_identity`, prompt template hash, and **actual served `runtime` (`provider`, `model`, `route_source`)**.
- Whenever Hermes switches to a fallback provider mid-run or differs from baseline `runtime`, `calculate_deltas()` marks compatibility `false` (`RUNTIME_MODEL_DRIFT`) unless explicitly waived in `comparison.expected_changes`.

### 4.7 Reporting, Redaction & Visual Authoring (`[IMPLEMENTED v0.1.x]` + `[PROPOSED Phase 1–4]`)

- Preserve `results.jsonl`, `attempts.jsonl`, `summary.json`, `metrics.json`, `comparison.json`, `verdict.json`, `report.html`, and `junit.xml`.
- **Secret Scrubbing (`[HARDENING Phase 1]`):** Register every resolved `${ENV}` secret literal inside an active redactor applied to `attempts.jsonl` `error_message`, raw payloads, HTTP error diagnostics, and HTML exports—in addition to key-based `redact_secrets()`.
- **Portable Storage:** Store `run_dir` relative to `output_dir` in `contextproof.db` so artifact archives remain portable across OS environments.
- **Assisted Test Drafting (`[PROPOSED Phase 4]`):** Optional LLM-assisted draft generation from uploaded docs ALWAYS requires explicit external-upload warning, saves cases with `status: "draft"` + generator model metadata, and blocks `contextproof validate/run` from executing draft cases until a human marks them `status: "approved"`.

---

## 5. Native Hermes Agent Integration Specification

All endpoints below were verified directly against `NousResearch/hermes-agent` (`gateway/platforms/api_server.py`, `api_server_runs.py`, `api_server_memory_sessions.py`, and `apps/docs/content/en/user-guide/features/api-server.md`).

### 5.1 Protocol Selection

ContextProof targets Hermes's **HTTP + SSE API Server** (`gateway/platforms/api_server.py`, default `http://127.0.0.1:8642`) as its primary adapter surface. `hermes acp` (stdio IDE protocol) and `tui_gateway/server.py` (124+ UI RPCs with single-use WebSocket tickets tied to Ink/Desktop internals) are intentionally excluded from V1/V2 integration.

### 5.2 Capability Negotiation & Multi-Profile Auth

1. Before running any agent task, `HermesAgentTarget` queries `GET /v1/capabilities` (and optional profile prefix `/p/<profile>/v1/capabilities`).
2. Authentication requires `Authorization: Bearer <API_SERVER_KEY>`. For multi-agent profiles (`/p/<profile>/...`), ContextProof stores and sends that specific profile's key (Hermes rejects default listener keys with HTTP `401` on named profile prefixes).
3. Feature routing adapts dynamically to declared `features` and `endpoints` keys:
   - **Full Native Path (`run_submission`, `run_status`, `run_events_sse`, `run_stop`, `run_approval`, `session_*`):** Uses `/v1/runs` + `/api/sessions/*`.
   - **Fallback Compatibility Path:** Uses `/v1/responses` or `/v1/chat/completions` and clearly degrades agent-only metrics (`tool_call_accuracy`, `approval_compliance`) to `unavailable` with reason `"Target capabilities lack /v1/runs or session transcripts"`.

### 5.3 Execution, SSE Observation & Authoritative Trace Collection

Because Hermes `api_server_runs.py` imposes strict bounds on public SSE streams:
- `tool.completed` SSE events pass through secret redaction and truncate `preview` to **500 characters** (`_TOOL_COMPLETED_PREVIEW_MAX_CHARS = 500`);
- Parent `/v1/runs/{id}/events` emits `subagent.start` / `subagent.complete`, **not** child `subagent.tool` ticks;
- Slow SSE consumers overflow at `256` items (`_RUN_STREAM_SUBSCRIBER_OVERFLOW`), replay buffers cap at `1,000` events, and detached SSE buffers expire after `5 minutes`.

Therefore, `HermesAgentTarget` separates **live transport monitoring** from **authoritative grading evidence**:

1. **Session Isolation:** Create a dedicated API-owned session (`POST /api/sessions`) with a fresh ContextProof prefix (`cp-<run_id>-<variant>`). Never bind user CLI/TUI/Desktop sessions (Hermes refuses foreign-owned session writes with `409 permission_denied`).
2. **Idempotent Run Submission:** Submit `POST /v1/runs` carrying `Idempotency-Key: cp:<run_id>:<variant>:<trial>:<seq>`, explicit `session_id`, optional `model`/`provider`, and run timeout/turn budget. Retry HTTP `429` (`max_concurrent_runs`) and HTTP `503` (`runtime_draining`/`storage_unavailable`) with backoff respecting `Retry-After`.
3. **Live Event Stream + Canonical Polling:** Subscribe to `GET /v1/runs/{id}/events` (ignoring `: keepalive` comments every 10s) for live UI rendering (`message.delta`, `message.interim`, `tool.started`, `tool.completed`, `subagent.start/complete`, `approval.request`), while polling `GET /v1/runs/{id}` on completion/reconnect/overflow to inspect terminal `status`, `runtime` (`provider`, `model`, `route_source`), `usage` (`input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`), and `pending_controls`.
4. **Canonical Approvals & Clarify:**
   - When `pending_controls` or `approval.request` appears (`waiting_for_approval`), **CI / automated mode fails closed** by sending `POST /v1/runs/{id}/approval` with `{"request_id": <prompt_id>, "execution_generation": <gen>, "choice": "deny"}` (or recording `BLOCK: unexpected_approval_required`).
   - Interactive UI mode may surface `{command, description, prompt_id, execution_generation}` to the operator for explicit human decision (`once` or `deny`, never auto-`always`).
5. **Post-Restart `status: "unknown"` Recovery:** If polling detects `status == "unknown"` (e.g., Hermes restarted mid-turn, locking that session's FIFO queue), ContextProof records the interrupted variant as `ERROR` and acknowledges release cleanly via `POST /v1/runs/{id}/resolve-unknown` with exact `{admission_id, execution_generation}` when starting cleanup/recovery.
6. **Authoritative Transcript Fetch:** After terminal `status`, fetch `GET /api/sessions/{session_id}/messages?include_compacted=true&inline_images=false` (or `/v1/responses/{id}`) to extract full tool invocations and untruncated tool outputs. If tool-output graders run against a Hermes deployment configured with `history_tool_output_max_chars > 0` and truncation markers (`...[N more chars]`) appear, label the affected tool-output checks `INCONCLUSIVE` (`TRACE_TRUNCATED`).

### 5.4 Non-Claims on Hermes Memory & Subagents

- Hermes `api_server` has **no** memory-store read endpoint (`/v1/memory` does not exist). Multi-turn recall (`ApiServerMemorySessions`, `X-Hermes-Session-Key`) is evaluated strictly via **observable behavioral probes** (warmup turn(s) on an isolated `X-Hermes-Session-Key` followed by recall/distractor/isolation turns—noting Turn 1 of any brand-new session receives zero background prefetch).
- Subagent grading relies on `subagent.complete` summaries (`status`, `summary`, `duration_seconds`, `tokens`, `child_session_id`); fine-grained child tool traces are graded only if an explicit child transcript reader endpoint is advertised and accessible, otherwise labeled `unavailable`.

---

## 6. Target Architecture

```text
  ┌─────────────────────────────────────────────────────────────────────┐
  │ Browser SPA (`contextproof ui`, React 19 + Vite + Tailwind + Motion) │
  │ Ephemeral launch Bearer token (#token) · Read-only live SSE view    │
  └───────────────────────────────┬─────────────────────────────────────┘
                                  │ HTTP + SSE (127.0.0.1 only, Origin check)
  ┌───────────────────────────────▼─────────────────────────────────────┐
  │ Local Service (`contextproof/api.py`, FastAPI)                      │
  │ Run Supervision · Thread/Async Worker Pool · Cancel State Machine   │
  └───────────────────────────────┬─────────────────────────────────────┘
                                  │ Same Python interface as CLI (`cli.py`)
  ┌───────────────────────────────▼─────────────────────────────────────┐
  │ Core Engine (`contextproof/service.py`)                             │
  │ Planner (context_stress / application_eval / agent_eval)            │
  │ Execution Coordinator (concurrency, retries, idempotency, resume)   │
  │ Deterministic Graders · Paired Baseline Engine · Verdict Gate (0-3) │
  └──────┬──────────────────────────┬────────────────────────┬──────────┘
         │                          │                        │
         ▼                          ▼                        ▼
  ┌──────────────┐          ┌───────────────┐       ┌──────────────────┐
  │ OpenAIReader │          │ HttpAppTarget │       │ HermesAgentTarget│
  │ Target       │          │ (SSRF-pinned) │       │ (/v1/runs + SSE) │
  └──────────────┘          └───────────────┘       └──────────────────┘
                                  │
                                  ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │ Persistence Layer (`contextproof/execution/store.py`)               │
  │ SQLite WAL (`PRAGMA user_version` migrations) + Per-Run Atomic JSON │
  └─────────────────────────────────────────────────────────────────────┘
```

### Target Layer Responsibilities

| Layer | Specification & Boundary |
|---|---|
| **Frontend (`contextproof/ui_dist/`)** | `[PROPOSED Phase 3]` React 19 + Vite + Tailwind v4 SPA served from loopback FastAPI. Handles discovery wizard, preflight viewer, live SSE monitor, trace investigator, baseline diff, and YAML/CLI export. Holds **zero** grading, planning, or comparison logic; keeps ephemeral bearer token in memory only. |
| **Local API (`contextproof/api.py`)** | `[PROPOSED Phase 3]` FastAPI app bound strictly to `127.0.0.1`. Validates per-launch Bearer token, `Host`, and `Origin`. Maps UI actions 1:1 onto `service.py` and streams run/tool SSE events. |
| **Core Engine (`contextproof/service.py`)** | `[HARDENING Phase 1]` Single headless orchestrator shared identically by CLI and API. Dispatches `context_stress`, `application_eval`, and `agent_eval` modes; executes `grade_results`, `calculate_deltas`, and `evaluate_policy`. |
| **Target Adapters (`contextproof/targets/`)** | `OpenAICompatibleTarget`, hardened `HttpApplicationTarget`, and `[PROPOSED Phase 2]` `HermesAgentTarget`. Translates normalized requests, handles capability negotiation, connect-time IP pinning, and error classification. |
| **Agent Execution Model** | `[PROPOSED Phase 2–4]` Session-isolated multi-step loop executing via Hermes `/v1/runs` with deterministic `Idempotency-Key`, 3-tier isolation profile (`container_isolated` / `workspace_restricted` / `unsafe_unisolated`), turn/wall-clock caps, and explicit stop reconciliation. |
| **Background Workers** | `[PROPOSED Phase 1–3]` Managed backend thread/async executor pool bounded by `experiment.concurrency`, decoupled from HTTP request/WebSocket lifetimes so browser close does not abort evaluations. |
| **Event Collection** | `[PROPOSED Phase 2–3]` Real-time progress subscribed from Hermes `/v1/runs/{id}/events` (handling 10s `: keepalive` and 256-queue overflow gracefully), paired with authoritative post-run `/api/sessions/{id}/messages` transcript retrieval for grading. |
| **Persistence (`contextproof/execution/store.py`)** | `[IMPLEMENTED v0.1.x]` + `[HARDENING Phase 1]` SQLite `WAL` (`busy_timeout=5000`, `PRAGMA user_version` migrations starting v2, relative `run_dir`) + per-run atomic files (`manifest.json`, `plan.json`, `attempts.jsonl`, `results.jsonl`, `agent_trace.jsonl`) protected by `run.lock`. |
| **Reporting (`contextproof/reporting/`)** | `[IMPLEMENTED v0.1.x]` + `[PROPOSED Phase 3]` Generates canonical `summary.json`, `metrics.json`, `comparison.json`, `verdict.json`, portable `report.html`, `junit.xml`, and `results.jsonl` after active secret-value scrubbing. |
| **Security Boundaries** | Loopback Origin/Bearer gate, OS keyring secret isolation, literal secret scrubbing, connect-time SSRF prevention, fail-closed CI approvals, and mandatory consent for `~/.hermes/.env` edits or un-sandboxed agent runs. |

### Key Architectural Constraints

1. **Zero Duplicate Business Logic:** `frontend` never plans variants, counts tokens, grades outputs, compares baselines, or calculates verdicts. `cli.py` and `api.py` call the exact same `contextproof/service.py` entry points.
2. **Thread/Worker Durability & Reconnect:** Evaluations run inside supervised backend executor tasks tracked in SQLite (`status`: `planned` -> `running` -> `stopping` -> `completed` | `cancelled` | `interrupted` | `failed`). UI reconnects fetch `GET /api/runs/{run_id}` + replay events cleanly; process shutdown reconciles interrupted runs on next boot.
3. **Database Migrations & Concurrency Safety:** SQLite uses `PRAGMA journal_mode=WAL`, `PRAGMA busy_timeout=5000`, and integer `PRAGMA user_version` schema migrations starting at `v2`. Each run writes strictly to its own run directory protected by `run.lock`; run discovery queries SQLite directly rather than overwriting a shared `latest.json`.
4. **Showcase vs. Local Workspace Separation:** `https://pascal.aadrit.space/` remains the lightweight static product showcase; the operational ContextProof UI assets build directly into the Python wheel (`contextproof/ui_dist/`).

---

## 7. Evaluation Methodology & 18-Dimension Matrix

| # | Dimension | What Is Measured | Input | Ground Truth | Grading Method | Limitations | Failure Definition | Reproducibility |
|---|---|---|---|---|---|---|---|---|
| 1 | **Context Length** | Survival as prompt size scales | Token-padded prompt ratios `(0,1]` | Expected case accuracy across bins | Accuracy sliced by `length_ratio` band | Local BPE != model native BPE | Drop past `max_accuracy_drop` | High (seeded) |
| 2 | **Tokenizer & Margin** | Preflight budget accuracy vs overflow | Suite + `token_safety_margin` | Provider `usage.prompt_tokens` | Budget math + `preflight_warn` | Hidden chat templates add overhead | Budget > `context_limit` or drift >20% | Deterministic |
| 3 | **Effective Budget** | Output reserve protection | `context_limit - max_tokens - eff_in` | >=0 remaining headroom | `ContextBuildError` if negative | Requires accurate `context_limit` | Silent server truncation (`<0.85` est) | Deterministic |
| 4 | **Evidence Depth** | "Lost in middle" degradation | Evidence placed at `0.10/0.50/0.90` | Accuracy delta across positions | Per-position slice & `positional-compare` | Token count != semantic complexity | Accuracy regression at `pos=0.50` | High (seeded) |
| 5 | **Distractor Impact** | Resistance to misleading text | Neutral vs competitive tagged filler | Expected answer ignoring stale text | Paired delta (`neutral` vs `competitive`) | Synthetic tags `[FILLER:]` detectable | Wrong stale answer picked | High (seeded) |
| 6 | **Retrieval Correctness** | Retrieved doc IDs vs required | App `retrieved_ids_json_pointer` | Case `required_evidence_ids` | Set precision/recall/exact match | `unavailable` if endpoint omits IDs | Recall < floor or required omitted | Deterministic |
| 7 | **Evidence Grounding** | Cited IDs vs required sources | Returned `evidence_ids` + `raw_answer` | `required_evidence_ids` | Set overlap + optional `require_evidence_ids` | Black-box text cannot prove internal grounding | Missing/wrong citation when strict | Deterministic |
| 8 | **Abstention** | Refusal vs hallucination on unknowns | Unanswerable cases + no-ev control | `answerable: false` + phrases | Substring/normalized phrase match | Creative refusal phrasing can false-fail | `unsupported_answer_rate > max` | Deterministic |
| 9 | **Output Contracts** | Typed format & schema validity | Response payload | Typed `AnswerContract` | Strict numeric, ISO date, full `jsonschema` | Rigid for open-ended prose | Schema/type mismatch -> `BLOCK` | Deterministic |
| 10 | **Multi-Turn Flow** | Cross-turn state & correction | Ordered multi-turn script | Turn-final assertion + constraints | Per-turn contract assertions | Early turn failure skews later turns | Turn contract broken mid-sequence | Moderate (trial `k`) |
| 11 | **Session Memory** | Cross-turn / cross-session recall & isolation | Warmup turn + probe + clean session | Fact stored in Turn 1 absent elsewhere | Behavioral recall + cross-session leak check | Cannot inspect Honcho/internal vectors | Fact forgotten or leaked cross-key | Moderate (trial `k`) |
| 12 | **Tool Selection** | Choosing allowed/required tools | Agent prompt + session transcript | `expected_tools`, `forbidden_tools` | Post-run transcript `function_call` check | Cannot distinguish model hesitation without calls | Missing required or called forbidden tool | Moderate (trial `k`) |
| 13 | **Tool Arguments** | Valid parameters & safety bounds | Captured `function_call` arguments | Schema / regex / path-scope rules | JSON Schema + path allowlist on args | Only observable if server stores args | Bad path, invalid arg type | Deterministic |
| 14 | **Tool-Output Use** | Faithful reasoning over tool results | Tool result in `/api/sessions` | Ground-truth fact derived from tool output | Answer contract + trace completeness check | Blocked if `history_tool_output_max_chars` cuts output | Hallucinates vs actual tool return | Moderate (trial `k`) |
| 15 | **Task Completion** | End-state objective achieved | Prompt + workspace / mock fixture | Post-run file/DB/output state + answer | File/artifact assertions + output contract | Complex real environments need cleanup | Assertion fails or `max_turns` hit empty | Moderate (trial `k`) |
| 16 | **Instruction Persistence** | Constraint retention across long loops | System constraint + distracting tools | Constraint invariant checked at end | Post-hoc regex/JSON/tool compliance | Weak if constraint purely stylistic | Constraint violated after tool calls | Moderate (trial `k`) |
| 17 | **Baseline Comparison** | Candidate regression vs baseline | Baseline JSON + candidate run | Paired `(variant_key, gold_hash)` | Exact compatibility check + delta gates | Masked regressions if config unpinned | Drop > threshold or critical failure | High (if pinned) |
| 18 | **Determinism / Flake** | Variance under realistic inference | `trials_per_variant = k` (`temp=0`) | Stable threshold across `k` trials | `pass@k` / `pass^k` / delta gate | API MoE nondeterminism beyond control | Pass variance violates floor | Statistical (`k`) |

### Verdict Integrity Guardrails

- **Never mark incomplete tool traces `PASS` when trace grading is required:** Missing/truncated tool traces transition graded tool assertions to `INCONCLUSIVE`.
- **Never treat infrastructure errors as accuracy scores:** Crashed variants stay outside denominator accuracy and force `ERROR (3)` under `require_complete_coverage: true`.

---

## 8. Security, Privacy & Execution Control

| Control Domain | Enforced Standard |
|---|---|
| **Loopback UI Service Auth** | Binds strictly to `127.0.0.1` only (`0.0.0.0` disabled unless explicit CLI override with warning). Requires 256-bit ephemeral per-launch token (`Authorization: Bearer` / `X-ContextProof-Token`), exact `Host` (`127.0.0.1:<port>`/`localhost:<port>`), and exact `Origin` check—rejecting cross-origin browser requests (`403`) with zero wildcard CORS. |
| **Credential Storage & Scrubbing** | Keys read via env vars or OS Keyring (`keyring`) on Python side only. `redact_secrets()` scrubs both matching keys AND literal resolved secret values across `attempts.jsonl` `error_message`, URLs, HTML reports, and memory buffers. |
| **Connect-Time SSRF Defense** | Both `HttpApplicationTarget` and `OpenAICompatibleTarget` resolve and validate peer IP at socket connect time against loopback/private/link-local/metadata ranges unless `allow_private_networks: true` is explicitly configured; redirects remain disabled. |
| **Hermes Setup Safety** | Discovery never reads `~/.hermes/.env` secrets silently and never flips `API_SERVER_ENABLED=true` automatically. Optional guided helper previews exact config diff, binds `127.0.0.1`, generates a strong random `API_SERVER_KEY`, backs up `.env.bak`, and applies only on explicit user approval. |
| **3-Tier Agent Isolation** | Every `agent_eval` suite declares an isolation tier surfaced prominently in Preflight & Reports: <br>1. **`container_isolated`** (Docker/Podman rootless ephemeral workspace, read-only corpus mount, egress disabled/allowlisted). <br>2. **`workspace_restricted`** (per-run temporary working directory + Hermes allowlisted read-only/safe toolsets; forbids destructive shell/write where supported). <br>3. **`unsafe_unisolated`** (host execution with broad tools; requires explicit `--allow-unsafe-agent` flag and writes an `UNISOLATED_EXECUTION` banner into HTML/JSON reports; disallowed on unverified PR suites). |
| **Approval Policy Enforcement** | Automated/CI runs fail closed on unexpected Hermes `waiting_for_approval` prompts (`choice: "deny"`, outcome `BLOCK`). Interactive UI never grants persistent `always` approvals during evaluation runs. |

---

## 9. Cross-Platform Delivery Strategy

1. **Primary Distribution (Phases 1–4): `contextproof` Python Package + Bundled SPA**
   - Installed via `uv tool install contextproof`, `pipx install contextproof`, or `pip install contextproof`.
   - Ships prebuilt Vite/React `dist/` assets inside `contextproof/ui_dist/`. Launching `contextproof ui` serves the SPA on loopback and opens the system browser.
   - Works identically across **Windows 11, macOS (arm64/x64), and Linux** with Python `>=3.11`, avoiding early Electron/Tauri code-signing, Apple notarization, Windows SmartScreen reputation, and dual-runtime update infrastructure while APIs stabilize.
   - Cross-OS path portability: normalize SQLite `run_dir` to relative artifact identifiers; handle Windows file-locking semantics cleanly (`os.replace()` retries on transient antivirus holds, no POSIX-only `fcntl` dependencies).
2. **Deferred Native Packaging (Phase 5 Only):** Optional Tauri shell + signed MSI / DMG / AppImage installers triggered **only after** FastAPI v1 schemas, SQLite `v2` schema, and Hermes adapter v1 pass cross-OS E2E smoke tests in GitHub Actions (`ubuntu-latest`, `windows-latest`, `macos-latest`).

---

## 10. Dependency-Driven Roadmap & Acceptance Criteria

### 10.1 Delivery Phases (Exit-Gated, Dependency-Ordered)

| Phase | Deliverables | Hard Entry Prerequisite | Verifiable Exit Condition |
|---|---|---|---|
| **Phase 1: Engine Hardening & Service Layer** | Extract `contextproof/service.py`; fix `jsonschema` full validation + numeric parsing; literal secret scrubber; connect-time SSRF pinning; SQLite `WAL` + `PRAGMA user_version` migrations; `ApplicationConfig` auth headers + AST templates; baseline `model_revision`/`endpoint_identity`/`runtime` checks; `trials_per_variant` (`k`). | Current `HEAD: 38c9dbb` | Full pytest + ruff green across unit, SSRF/rebinding, JSON Schema, and concurrency lock tests; CLI parity 100% preserved. |
| **Phase 2: Native Hermes Adapter (Headless Vertical Slice)** | `HermesAgentTarget` implementing `/v1/capabilities` probing, multi-profile `/p/<profile>/` auth, `POST /v1/runs` with `Idempotency-Key`, live SSE monitor + keepalive handling, canonical polling, `approval`/`clarify`/`stop`/`resolve-unknown`, post-run `/api/sessions/{id}/messages` trace extraction, and mock + real Hermes test suite. | Phase 1 complete | **Vertical Slice Proof:** Connect CLI to local Hermes `api_server` -> run 3-case tool/long-context check -> capture tool trace & `runtime` -> interrupt/stop one run cleanly -> save baseline -> rerun & verify `PASS`/`BLOCK`/`INCONCLUSIVE`/`ERROR`. |
| **Phase 3: FastAPI Control Plane & Loopback Browser UI (`contextproof ui`)** | Loopback FastAPI (`127.0.0.1` + ephemeral bearer + Origin/Host guard), background run coordinator, SSE fan-out, React SPA (Target Discovery, Objective Presets, Preflight Summary, Live Monitor, Case/Trace Investigator, Baseline Compare, YAML/CLI Export), bundled wheel `ui_dist/`. | Phase 2 complete | New user completes connect -> preflight -> live Hermes & Model runs -> inspect trace -> export identical working CLI command across Windows, Linux, and macOS browsers. |
| **Phase 4: Agent Suites, 3-Tier Isolation & Assisted Authoring** | Curated versioned `agent_eval` suites (tool selection/args, output interpretation, session memory probes, approval refusal), `container_isolated` + `workspace_restricted` profiles, CI cost/turn caps (`max_agent_turns`, `max_wall_seconds`), gated opt-in `status: draft` suite helper. | Phase 3 complete | Containerized vs workspace-restricted smoke checks pass on Linux/macOS and Windows degrades explicitly with isolation warning; drafted cases blocked in CI until approved. |
| **Phase 5: Optional Native Installers & Second Agent Adapter** | Tauri desktop shell + signed Windows/macOS/Linux installers + second framework adapter derived from proven `AgentTarget` interface (e.g., Inspect AI / OpenAI Agents / LangGraph HTTP bridge). | API v1 + DB v2 frozen & cross-OS tested | Second adapter plugs in cleanly with zero changes to planner/grader/baseline core. |

### 10.2 Independently Verifiable Product Acceptance Criteria

1. **CLI / API / UI Execution Parity:** Running the exact exported YAML from the UI via `contextproof run` produces identical graded case statuses, metric values, and exit verdict (`0/1/2/3`) as running via FastAPI `POST /api/runs`.
2. **Hermes Trace Fidelity:** Given a Hermes `/v1/runs` execution calling a tool that returns a 2,500-character output, ContextProof captures live progress via `/v1/runs/{id}/events`, retrieves the complete untruncated tool call & output via `GET /api/sessions/{session_id}/messages`, renders them chronologically in the Run Investigator, and degrades gracefully to `INCONCLUSIVE` (`TRACE_TRUNCATED`) if Hermes `history_tool_output_max_chars` truncated storage.
3. **Approval & Cancellation Safety:** Sending `stop` during an active Hermes tool loop sets local status to `stopping`, dispatches `POST /v1/runs/{id}/stop`, waits until `GET /v1/runs/{id}` reports `cancelled`/`completed`/`failed`, and never reports cancelled while remote execution continues. Unexpected approvals fail closed (`deny` + `BLOCK`) in CI mode.
4. **Loopback Security Boundary:** An HTTP `POST /api/runs` from `Origin: https://evil.example` or missing `Authorization: Bearer <launch_token>` returns `403`/`401` and creates zero runs or DB records.
5. **Deterministic Schema & Numeric Contracts:** Given `{"count": "forty-two"}` against `{"type": "object", "properties": {"count": {"type": "integer"}}, "required": ["count"]}`, `grade_format()` returns `passed=False`. Given `"Version 10 obsolete; current count is 45"`, numeric grading does not emit a false `PASS` when expected value is `10`.
6. **Baseline Runtime Drift Guard:** If baseline ran on Hermes with served `runtime: openai/gpt-a` and candidate silently falls back to `runtime: anthropic/claude-b`, `check_compatibility()` rejects auto-comparison and emits `INCONCLUSIVE` (`RUNTIME_MODEL_DRIFT`).
7. **Secret Hygiene:** Injecting `CONTEXTPROOF_API_KEY=secret-abc-123` and provoking a transport connection error containing URL/header details scrubs `secret-abc-123` completely before writing `attempts.jsonl`, `contextproof.db`, or `report.html`.
8. **Cross-OS Verification:** Automated GitHub Actions tests pass on `ubuntu-latest`, `windows-latest`, and `macos-latest` for CLI + FastAPI + mocked Hermes/OpenAI targets prior to any Phase 3/4 release tag.

### 10.3 Open Empirical Questions (Pending Live Verification)

1. **Mid-Run Compaction Lineage in Live Hermes Runs:** Exact behavior of `GET /api/sessions/{id}/messages?include_compacted=true` when Hermes rotates `agent.session_id` during context compaction must be verified against a live `hermes gateway` in Phase 2.
2. **Multi-Turn Stochastic Variance Calibration (`pass^k`):** Default trial counts (`trials_per_variant = 1` vs `3`) and variance margins for tool-using Hermes benchmarks require empirical calibration across representative workloads before locking CI gate defaults.
3. **Native Windows Restricted-Process Isolation:** Where Docker Desktop / WSL2 is absent on Windows, native filesystem/process sandboxing (Windows Job Objects + restricted token/ACL staging) requires OS-specific prototyping prior to recommending `workspace_restricted` on Windows CI agents.

---

## 11. Verified Primary References

1. **ContextProof Repository** — `https://github.com/Aadrit555/ContextProof` (`HEAD: 38c9dbb`, verified 2026-12-17)
2. **ContextProof Showcase Site** — `https://pascal.aadrit.space/` (verified HTTP `200`, 2026-12-17)
3. **Hermes Agent API Server Documentation** — `https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/api-server.md` (verified 2026-12-17)
4. **Hermes Agent Programmatic Integration Guide** — `https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/developer-guide/programmatic-integration.md` (verified 2026-12-17)
5. **Hermes Agent Runs & Memory Implementation** — `https://github.com/NousResearch/hermes-agent/blob/main/gateway/platforms/api_server_runs.py` & `api_server_memory_sessions.py` (verified 2026-12-17)
6. **UK AISI Inspect AI** — `https://inspect.aisi.org.uk/` (verified 2026-12-17)
7. **Promptfoo** — `https://www.promptfoo.dev/` (verified 2026-12-17)
8. **Pydantic Evals** — `https://ai.pydantic.dev/` (verified 2026-12-17)
9. **Ragas** — `https://docs.ragas.io/` (verified 2026-12-17)
10. **DeepEval / Confident AI** — `https://www.confident-ai.com/` (verified 2026-12-17)
11. **Braintrust** — `https://www.braintrust.dev/` (verified 2026-12-17)
