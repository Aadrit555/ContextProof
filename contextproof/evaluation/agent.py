"""Deterministic policy grader for observable agent execution traces."""

from __future__ import annotations

import json
from typing import Any

from jsonschema import ValidationError as JsonSchemaValidationError
from jsonschema import validate as jsonschema_validate

from contextproof.models import AgentTaskSpec, AgentTraceSummary


def grade_agent_trace(
    trace: AgentTraceSummary | None,
    spec: AgentTaskSpec | None,
) -> tuple[bool | None, list[str]]:
    """Evaluate observable tool calls, argument schemas, and approvals against AgentTaskSpec."""
    if spec is None or trace is None:
        return None, []

    reasons: list[str] = []
    if trace.trace_completeness == "unavailable":
        reasons.append("agent_trace_unavailable")
        return False, reasons

    called_tools = [tc.tool_name for tc in trace.tool_calls]
    called_set = set(called_tools)

    for forbidden in spec.forbidden_tools:
        if forbidden in called_set:
            reasons.append(f"forbidden_tool_invoked:{forbidden}")

    for expected in spec.expected_tools:
        if expected not in called_set:
            reasons.append(f"expected_tool_missing:{expected}")

    if spec.tool_argument_schemas:
        for tc in trace.tool_calls:
            schema = spec.tool_argument_schemas.get(tc.tool_name)
            if not schema:
                continue
            args: Any = tc.arguments
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    reasons.append(f"tool_args_invalid_json:{tc.tool_name}")
                    continue
            if not isinstance(args, dict):
                reasons.append(f"tool_args_not_object:{tc.tool_name}")
                continue
            try:
                jsonschema_validate(instance=args, schema=schema)
            except JsonSchemaValidationError as exc:
                reasons.append(f"tool_args_schema_invalid:{tc.tool_name}:{exc.message}")

    if trace.approvals_denied > 0 and not spec.allow_approval_prompt:
        reasons.append("unexpected_approval_prompt_denied")

    if trace.terminal_status in {"cancelled", "failed", "interrupted", "unknown"}:
        reasons.append(f"agent_terminal_status:{trace.terminal_status}")

    return len(reasons) == 0, reasons
