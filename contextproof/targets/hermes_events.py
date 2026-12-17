"""Hermes SSE stream parser and authoritative session-transcript trace extractor."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from contextproof.models import AgentTraceSummary, ToolCallRecord

_HISTORY_TRUNC_RE = re.compile(r"\.\.\.\[\d+\s+more\s+chars\]$")


@dataclass
class HermesSSEEvent:
    """Single parsed Server-Sent Event frame from Hermes."""

    event: str
    data: dict[str, Any] = field(default_factory=dict)
    raw_data: str = ""


def parse_sse_lines(lines: Iterable[str]) -> list[HermesSSEEvent]:
    """Parse SSE text lines, ignoring empty/comment ': keepalive' lines safely."""
    events: list[HermesSSEEvent] = []
    cur_event = "message"
    cur_data: list[str] = []

    def _flush() -> None:
        nonlocal cur_event, cur_data
        if not cur_data:
            cur_event = "message"
            return
        raw = "\n".join(cur_data).strip()
        if raw == "[DONE]":
            events.append(HermesSSEEvent(event="done", data={}, raw_data=raw))
        else:
            parsed: dict[str, Any] = {}
            try:
                val = json.loads(raw)
                if isinstance(val, dict):
                    parsed = val
            except ValueError:
                parsed = {"raw": raw}
            ev_name = str(parsed.get("event") or cur_event or "message")
            events.append(HermesSSEEvent(event=ev_name, data=parsed, raw_data=raw))
        cur_event = "message"
        cur_data = []

    for line in lines:
        ln = line.rstrip("\r\n")
        if not ln:
            _flush()
            continue
        if ln.startswith(":"):
            # Skip SSE keepalive / comment lines cleanly
            continue
        if ln.startswith("event:"):
            cur_event = ln[6:].strip()
        elif ln.startswith("data:"):
            cur_data.append(ln[5:].lstrip())
    _flush()
    return events


def extract_trace_from_sse(
    events: list[HermesSSEEvent],
    *,
    remote_run_id: str | None = None,
    session_id: str | None = None,
) -> AgentTraceSummary:
    """Build a non-authoritative summary trace from SSE frames (500-char preview cap)."""
    tool_by_id: dict[str, ToolCallRecord] = {}
    ordered_calls: list[ToolCallRecord] = []
    subagent_count = 0
    approvals_requested = 0
    terminal_status = "completed"
    seq = 0

    for ev in events:
        ename = ev.event
        data = ev.data
        if ename == "tool.started":
            seq += 1
            cid = str(data.get("tool_call_id") or f"sse-{seq}")
            rec = ToolCallRecord(
                tool_name=str(data.get("tool") or "unknown"),
                arguments=data.get("preview"),
                call_id=cid,
                seq=seq,
            )
            tool_by_id[cid] = rec
            ordered_calls.append(rec)
        elif ename == "tool.completed":
            cid = str(data.get("tool_call_id") or "")
            rec = tool_by_id.get(cid)
            if rec is None:
                seq += 1
                rec = ToolCallRecord(
                    tool_name=str(data.get("tool") or "unknown"),
                    call_id=cid or f"sse-{seq}",
                    seq=seq,
                )
                ordered_calls.append(rec)
            preview = data.get("preview")
            rec.output = str(preview) if preview is not None else None
            if rec.output and (len(rec.output) >= 497 and rec.output.endswith("...")):
                rec.output_truncated = True
            dur_s = data.get("duration")
            if isinstance(dur_s, (int, float)):
                rec.duration_ms = round(float(dur_s) * 1000.0, 2)
            rec.is_error = bool(data.get("error", False))
        elif ename == "subagent.start":
            subagent_count += 1
        elif ename in ("approval.request", "run.approval"):
            approvals_requested += 1
        elif ename in ("run.failed", "run.cancelled", "run.interrupted", "run.completed"):
            terminal_status = ename.split(".", 1)[1]

    trunc = any(tc.output_truncated for tc in ordered_calls)
    return AgentTraceSummary(
        remote_run_id=remote_run_id,
        session_id=session_id,
        terminal_status=terminal_status,
        turn_count=1 if ordered_calls else 0,
        tool_calls=ordered_calls,
        subagent_count=subagent_count,
        approvals_requested=approvals_requested,
        trace_completeness="partial",
        truncation_detected=trunc,
        notes=["Derived from SSE stream previews only (subject to 500-char preview cap)."],
    )


def extract_trace_from_messages(
    messages: list[dict[str, Any]],
    *,
    remote_run_id: str | None = None,
    session_id: str | None = None,
    sse_summary: AgentTraceSummary | None = None,
) -> AgentTraceSummary:
    """Build authoritative AgentTraceSummary from GET /api/sessions/{id}/messages."""
    calls_by_id: dict[str, ToolCallRecord] = {}
    ordered_calls: list[ToolCallRecord] = []
    turn_count = 0
    seq = 0
    trunc_detected = False

    for msg in messages:
        role = str(msg.get("role") or "")
        if role == "user":
            turn_count += 1

        # OpenAI / Hermes assistant tool_calls
        for tc in msg.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            seq += 1
            fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
            tname = str(fn.get("name") or tc.get("name") or "unknown")
            raw_args = fn.get("arguments", tc.get("arguments"))
            if isinstance(raw_args, str):
                if _HISTORY_TRUNC_RE.search(raw_args):
                    trunc_detected = True
                try:
                    parsed_args: Any = json.loads(raw_args)
                except ValueError:
                    parsed_args = raw_args
            else:
                parsed_args = raw_args
            cid = str(tc.get("id") or tc.get("call_id") or f"msg-{seq}")
            rec = ToolCallRecord(
                tool_name=tname,
                arguments=parsed_args,
                call_id=cid,
                seq=seq,
            )
            calls_by_id[cid] = rec
            ordered_calls.append(rec)

        # Standalone Responses-style function_call item
        if msg.get("type") == "function_call":
            seq += 1
            cid = str(msg.get("call_id") or msg.get("id") or f"fc-{seq}")
            raw_args = msg.get("arguments")
            parsed_args = raw_args
            if isinstance(raw_args, str):
                if _HISTORY_TRUNC_RE.search(raw_args):
                    trunc_detected = True
                try:
                    parsed_args = json.loads(raw_args)
                except ValueError:
                    parsed_args = raw_args
            rec = ToolCallRecord(
                tool_name=str(msg.get("name") or "unknown"),
                arguments=parsed_args,
                call_id=cid,
                seq=seq,
            )
            calls_by_id[cid] = rec
            ordered_calls.append(rec)

        # Tool output row or Responses function_call_output
        if role == "tool" or msg.get("type") == "function_call_output":
            cid = str(msg.get("tool_call_id") or msg.get("call_id") or "")
            out_val = msg.get("output") if "output" in msg else msg.get("content")
            out_str = out_val if isinstance(out_val, str) else json.dumps(out_val, ensure_ascii=False)
            is_trunc = bool(_HISTORY_TRUNC_RE.search(out_str))
            if is_trunc:
                trunc_detected = True
            rec = calls_by_id.get(cid)
            if rec is None:
                seq += 1
                rec = ToolCallRecord(
                    tool_name=str(msg.get("name") or "tool"),
                    call_id=cid or f"out-{seq}",
                    seq=seq,
                )
                ordered_calls.append(rec)
            rec.output = out_str
            rec.output_truncated = is_trunc
            rec.is_error = bool(msg.get("is_error") or ("\"error\"" in out_str and "BLOCKED:" in out_str))

    return AgentTraceSummary(
        remote_run_id=remote_run_id,
        session_id=session_id,
        terminal_status=sse_summary.terminal_status if sse_summary else "completed",
        turn_count=max(turn_count, 1 if messages else 0),
        tool_calls=ordered_calls,
        subagent_count=sse_summary.subagent_count if sse_summary else 0,
        approvals_requested=sse_summary.approvals_requested if sse_summary else 0,
        approvals_denied=sse_summary.approvals_denied if sse_summary else 0,
        trace_completeness="partial" if trunc_detected else "full",
        truncation_detected=trunc_detected,
        notes=(
            ["Server history_tool_output_max_chars truncated one or more tool payloads."]
            if trunc_detected
            else []
        ),
    )
