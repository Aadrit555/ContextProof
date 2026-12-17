"""Integration tests for native HermesAgentTarget, SSE parsing, approvals, and recovery."""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from contextproof import service
from contextproof.cli import app
from contextproof.config import HermesConfig
from contextproof.models import (
    AgentTaskSpec,
    AnswerContract,
    AnswerContractType,
    ExecutionMode,
    Severity,
    TaskFamily,
    TestCase,
    VerdictStatus,
)
from contextproof.targets.base import TargetRequest
from contextproof.targets.hermes_agent import HermesAgentTarget
from contextproof.targets.hermes_events import extract_trace_from_messages, parse_sse_lines
from contextproof.targets.openai_compatible import TransportError


def test_hermes_sse_keepalive_and_truncation_detection() -> None:
    started_json = json.dumps(
        {
            "event": "tool.started",
            "tool": "read_file",
            "preview": '{"path":"README.md"}',
            "tool_call_id": "tc1",
        }
    )
    done_json = json.dumps(
        {
            "event": "tool.completed",
            "tool": "read_file",
            "duration": 0.12,
            "error": False,
            "tool_call_id": "tc1",
            "preview": ("A" * 497) + "...",
        }
    )
    raw_lines = [
        ": keepalive",
        "",
        "event: tool.started",
        f"data: {started_json}",
        "",
        "event: tool.completed",
        f"data: {done_json}",
        "",
        "event: run.completed",
        'data: {"event":"run.completed"}',
        "",
    ]
    parsed = parse_sse_lines(raw_lines)
    assert len(parsed) == 3

    trunc_trace = extract_trace_from_messages(
        [
            {"role": "user", "content": "hi"},
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "tc1",
                        "function": {"name": "read_file", "arguments": '{"path":"README.md"}'},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "tc1", "content": "header...[1800 more chars]"},
        ]
    )
    assert trunc_trace.truncation_detected is True
    assert trunc_trace.trace_completeness == "partial"


def test_hermes_native_runs_full_transcript_and_multiprofile(tmp_path: Path) -> None:
    os.environ["HERMES_TEST_KEY"] = "hermes-secret-profile"
    long_tool_output = "ROUTE_COUNT=45\n" + ("padding_line\n" * 200)
    assert len(long_tool_output) > 2000
    seen_paths: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_paths.append(req.url.path)
        assert req.headers.get("Authorization") == "Bearer hermes-secret-profile"
        p = req.url.path
        if p == "/p/coder/v1/capabilities":
            return httpx.Response(
                200,
                json={
                    "object": "hermes.api_server.capabilities",
                    "platform": "hermes-agent",
                    "model": "coder",
                    "auth": {"type": "bearer", "required": True},
                    "features": {
                        "chat_completions": True,
                        "run_submission": True,
                        "run_status": True,
                        "run_events_sse": True,
                        "run_stop": True,
                        "run_approval": True,
                        "run_unknown_resolution": True,
                        "session_messages": True,
                    },
                    "endpoints": {"runs": ["POST", "/v1/runs"], "run_approval": ["POST", "/v1/runs/{run_id}/approval"]},
                },
            )
        if p in ("/p/coder/v1/skills", "/p/coder/v1/toolsets"):
            return httpx.Response(200, json=[{"name": "terminal"}])
        if p == "/p/coder/api/sessions" and req.method == "POST":
            return httpx.Response(201, json={"id": "sess-api-001"})
        if p == "/p/coder/v1/runs" and req.method == "POST":
            assert req.headers.get("Idempotency-Key", "").startswith("cp:")
            return httpx.Response(202, json={"run_id": "run_h1", "status": "started"})
        if p == "/p/coder/v1/runs/run_h1/events":
            ev_done = json.dumps(
                {
                    "event": "tool.completed",
                    "tool": "read_file",
                    "tool_call_id": "tc1",
                    "duration": 0.05,
                    "error": False,
                    "preview": f"{long_tool_output[:497]}...",
                }
            )
            sse_body = (
                ": keepalive\n\n"
                "event: tool.started\n"
                'data: {"event":"tool.started","tool":"read_file","tool_call_id":"tc1","preview":"a.txt"}\n\n'
                "event: tool.completed\n"
                f"data: {ev_done}\n\n"
                "event: run.completed\n"
                'data: {"event":"run.completed"}\n\n'
            )
            return httpx.Response(200, text=sse_body, headers={"Content-Type": "text/event-stream"})
        if p == "/p/coder/v1/runs/run_h1":
            return httpx.Response(
                200,
                json={
                    "object": "hermes.run",
                    "run_id": "run_h1",
                    "status": "completed",
                    "session_id": "sess-api-001",
                    "model": "coder",
                    "output": "45",
                    "usage": {"input_tokens": 120, "output_tokens": 10},
                    "runtime": {"provider": "openai", "model": "gpt-5", "route_source": "raw_request"},
                },
            )
        if p == "/p/coder/api/sessions/sess-api-001/messages":
            return httpx.Response(
                200,
                json={
                    "messages": [
                        {"role": "user", "content": "Find route count"},
                        {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "tc1",
                                    "function": {"name": "read_file", "arguments": '{"path": "routes.txt"}'},
                                }
                            ],
                        },
                        {"role": "tool", "tool_call_id": "tc1", "content": long_tool_output},
                    ]
                },
            )
        return httpx.Response(404, json={"error": f"Unhandled {p}"})

    try:
        (tmp_path / "corpus").mkdir()
        (tmp_path / "corpus" / "manifest.json").write_text("[]", encoding="utf-8")
        case = TestCase(
            case_id="AG-1",
            task_family=TaskFamily.SINGLE_FACT,
            question="How many routes?",
            answerable=True,
            answer_contract=AnswerContract(type=AnswerContractType.INTEGER, value=45),
            severity=Severity.CRITICAL,
            agent_spec=AgentTaskSpec(
                expected_tools=["read_file"],
                forbidden_tools=["terminal"],
                tool_argument_schemas={
                    "read_file": {
                        "type": "object",
                        "required": ["path"],
                        "properties": {"path": {"type": "string"}},
                    }
                },
            ),
        )
        (tmp_path / "suite.jsonl").write_text(case.model_dump_json() + "\n", encoding="utf-8")
        cfg_file = tmp_path / "contextproof.yaml"
        cfg_file.write_text(
            "project:\n  name: hermes-e2e\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
            "model:\n  base_url: http://127.0.0.1:11434/v1\n  model: hermes-agent\n"
            "hermes:\n  enabled: true\n  url: http://127.0.0.1:8642\n  profile: coder\n"
            "  api_key_env: HERMES_TEST_KEY\n  model: coder\n",
            encoding="utf-8",
        )

        h_cfg = HermesConfig(
            enabled=True,
            url="http://127.0.0.1:8642",
            profile="coder",
            api_key_env="HERMES_TEST_KEY",
            model="coder",
        )
        target = HermesAgentTarget(h_cfg, transport=httpx.MockTransport(handler), poll_interval_seconds=0.01)
        res = service.run_project(cfg_file, target_override=target)
        assert res.verdict.status == VerdictStatus.PASS
        assert res.manifest.execution_mode == ExecutionMode.AGENT_EVAL
        assert res.manifest.served_provider == "openai"
        assert res.manifest.served_model == "gpt-5"
        vr = res.results[0]
        assert vr.tool_policy_passed is True
        assert vr.agent_trace is not None
        assert vr.agent_trace.trace_completeness == "full"
        assert len(vr.agent_trace.tool_calls[0].output or "") == len(long_tool_output)
        assert any(p.startswith("/p/coder/") for p in seen_paths)

        bpath = service.save_baseline_from_run(cfg_file, name="main")
        assert bpath.exists()
    finally:
        os.environ.pop("HERMES_TEST_KEY", None)


def test_hermes_approval_denied_and_unknown_status_resolution() -> None:
    approval_choices: list[str] = []
    unknown_acks: list[dict[str, object]] = []

    def handler_approval(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if p == "/v1/capabilities":
            return httpx.Response(
                200,
                json={
                    "features": {
                        "run_submission": True,
                        "run_status": True,
                        "run_events_sse": False,
                        "run_approval": True,
                        "run_unknown_resolution": True,
                        "session_messages": False,
                    },
                    "endpoints": {"runs": True, "run_approval": True, "run_unknown_resolution": True},
                },
            )
        if p == "/v1/runs" and req.method == "POST":
            return httpx.Response(202, json={"run_id": "run_app1", "status": "started"})
        if p == "/v1/runs/run_app1/approval":
            body = json.loads(req.content.decode("utf-8"))
            approval_choices.append(str(body.get("choice")))
            return httpx.Response(200, json={"ok": True})
        if p == "/v1/runs/run_app1":
            if not approval_choices:
                return httpx.Response(
                    200,
                    json={
                        "run_id": "run_app1",
                        "status": "waiting_for_approval",
                        "pending_controls": [{"prompt_id": "prm-1", "execution_generation": 3}],
                    },
                )
            return httpx.Response(200, json={"run_id": "run_app1", "status": "completed", "output": "ok"})
        if p == "/v1/runs/run_unk":
            return httpx.Response(
                200,
                json={
                    "run_id": "run_unk",
                    "status": "unknown",
                    "admission_id": "adm_9",
                    "execution_generation": 4,
                },
            )
        if p == "/v1/runs/run_unk/resolve-unknown":
            unknown_acks.append(json.loads(req.content.decode("utf-8")))
            return httpx.Response(200, json={"run_id": "run_unk", "outcome": "interrupted"})
        return httpx.Response(404)

    target = HermesAgentTarget(
        HermesConfig(enabled=True, url="http://127.0.0.1:8642", approval_policy="deny"),
        transport=httpx.MockTransport(handler_approval),
        poll_interval_seconds=0.01,
    )
    resp = target.complete(
        TargetRequest(
            variant_key="v1",
            case_id="c1",
            question="delete prod?",
            system_prompt="",
            user_prompt="delete prod?",
            rendered_context="",
        )
    )
    assert approval_choices == ["deny"]
    assert resp.agent_trace is not None
    assert resp.agent_trace.approvals_denied == 1

    # Verify unknown state sends resolve-unknown and raises TransportError
    def handler_unknown(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/v1/runs" and req.method == "POST":
            return httpx.Response(202, json={"run_id": "run_unk", "status": "started"})
        return handler_approval(req)

    unk_target = HermesAgentTarget(
        HermesConfig(enabled=True, url="http://127.0.0.1:8642"),
        transport=httpx.MockTransport(handler_unknown),
        poll_interval_seconds=0.01,
    )
    with pytest.raises(TransportError, match="unknown"):
        unk_target.complete(
            TargetRequest(
                variant_key="v2",
                case_id="c2",
                question="q",
                system_prompt="",
                user_prompt="q",
                rendered_context="",
            )
        )
    assert unknown_acks == [{"admission_id": "adm_9", "execution_generation": 4}]


def test_hermes_fallback_chat_completions_and_cli_discover() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/v1/capabilities":
            return httpx.Response(200, json={"features": {"chat_completions": True}})
        if req.url.path == "/v1/chat/completions":
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "hello"}}], "model": "hermes-agent"},
            )
        return httpx.Response(404)

    target = HermesAgentTarget(
        HermesConfig(enabled=True, url="http://127.0.0.1:8642"),
        transport=httpx.MockTransport(handler),
    )
    resp = target.complete(
        TargetRequest(
            variant_key="v1",
            case_id="c1",
            question="hi",
            system_prompt="",
            user_prompt="hi",
            rendered_context="",
        )
    )
    assert resp.answer_text == "hello"
    assert resp.agent_trace is not None
    assert resp.agent_trace.trace_completeness == "unavailable"

    runner = CliRunner()
    res = runner.invoke(app, ["targets", "hermes-setup-preview"])
    assert res.exit_code == 0
    assert "API_SERVER_ENABLED=true" in res.stdout


def test_hermes_sse_and_transcript_errors_recorded_in_notes() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if p == "/v1/capabilities":
            return httpx.Response(
                200,
                json={
                    "features": {
                        "run_submission": True,
                        "run_status": True,
                        "run_events_sse": True,
                        "sessions": True,
                    }
                },
            )
        if p == "/api/sessions" and req.method == "POST":
            return httpx.Response(201, json={"session_id": "sess-note-1"})
        if p == "/v1/runs" and req.method == "POST":
            return httpx.Response(202, json={"run_id": "run-note-1", "status": "started"})
        if p == "/v1/runs/run-note-1/events":
            return httpx.Response(503, json={"error": "sse temporarily down"})
        if p == "/v1/runs/run-note-1":
            return httpx.Response(
                200,
                json={
                    "run_id": "run-note-1",
                    "status": "completed",
                    "output": "45",
                    "session_id": "sess-note-1",
                    "usage": {"input_tokens": 20, "output_tokens": 2},
                },
            )
        if p == "/api/sessions/sess-note-1/messages":
            return httpx.Response(500, json={"error": "transcript unavailable"})
        return httpx.Response(404)

    target = HermesAgentTarget(
        HermesConfig(enabled=True, url="http://127.0.0.1:8642"),
        transport=httpx.MockTransport(handler),
        poll_interval_seconds=0.01,
    )
    resp = target.complete(
        TargetRequest(
            variant_key="v1",
            case_id="c1",
            question="count?",
            system_prompt="",
            user_prompt="count?",
            rendered_context="",
        )
    )
    assert resp.answer_text == "45"
    assert resp.agent_trace is not None
    notes_joined = " | ".join(resp.agent_trace.notes)
    assert "SSE stream returned HTTP 503" in notes_joined
    assert "Session transcript fetch returned HTTP 500" in notes_joined

