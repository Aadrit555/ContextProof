"""Phase 5 adapter conformance tests across all target implementations and wheel UI assets."""

from __future__ import annotations

import os
from pathlib import Path

import httpx

from contextproof.config import ApplicationConfig, HermesConfig, ModelConfig
from contextproof.evaluation.agent import grade_agent_trace
from contextproof.models import AgentTaskSpec
from contextproof.targets.conformance import assert_adapter_conformance
from contextproof.targets.generic_agent import GenericAgentHTTPTarget
from contextproof.targets.hermes_agent import HermesAgentTarget
from contextproof.targets.http_application import HttpApplicationTarget
from contextproof.targets.openai_compatible import OpenAICompatibleTarget


def test_all_adapters_pass_conformance_contract() -> None:
    os.environ["CONFORMANCE_SECRET"] = "secret-token-should-not-leak"
    try:
        # 1. OpenAI-compatible reader
        assert_adapter_conformance(
            lambda: OpenAICompatibleTarget(
                ModelConfig(
                    base_url="https://mock.local/v1",
                    model="m1",
                    api_key_env="CONFORMANCE_SECRET",
                ),
                transport=httpx.MockTransport(
                    lambda _r: httpx.Response(
                        200,
                        json={"choices": [{"message": {"content": "45"}}]},
                    )
                ),
            )
        )

        # 2. HttpApplicationTarget
        assert_adapter_conformance(
            lambda: HttpApplicationTarget(
                ApplicationConfig(
                    enabled=True,
                    url="https://app.example.com/ask?token=ignore",
                    auth_bearer_env="CONFORMANCE_SECRET",
                ),
                transport=httpx.MockTransport(
                    lambda _r: httpx.Response(200, json={"answer": "45", "sources": ["e1"]})
                ),
            )
        )

        # 3. HermesAgentTarget (fallback path)
        assert_adapter_conformance(
            lambda: HermesAgentTarget(
                HermesConfig(enabled=True, url="http://127.0.0.1:8642", api_key_env="CONFORMANCE_SECRET"),
                transport=httpx.MockTransport(
                    lambda r: httpx.Response(200, json={"features": {"chat_completions": True}})
                    if r.url.path == "/v1/capabilities"
                    else httpx.Response(200, json={"choices": [{"message": {"content": "45"}}]})
                ),
            )
        )

        # 4. GenericAgentHTTPTarget (second agent adapter)
        res = assert_adapter_conformance(
            lambda: GenericAgentHTTPTarget(
                "http://127.0.0.1:9100/invoke",
                api_key_env="CONFORMANCE_SECRET",
                transport=httpx.MockTransport(
                    lambda _r: httpx.Response(
                        200,
                        json={
                            "answer": "45",
                            "status": "completed",
                            "model": "langgraph-v2",
                            "tool_calls": [
                                {"name": "search_docs", "arguments": {"q": "routes"}, "output": "45"}
                            ],
                        },
                    )
                ),
            )
        )
        ok, reasons = grade_agent_trace(
            res.agent_trace,
            AgentTaskSpec(expected_tools=["search_docs"], forbidden_tools=["terminal"]),
        )
        assert ok is True, reasons
    finally:
        os.environ.pop("CONFORMANCE_SECRET", None)


def test_wheel_ui_dist_bundle_present() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    ui_index = repo_root / "contextproof" / "ui_dist" / "index.html"
    assert ui_index.exists()
    assets_dir = repo_root / "contextproof" / "ui_dist" / "assets"
    assert any(p.suffix == ".js" for p in assets_dir.iterdir())
    assert any(p.suffix == ".css" for p in assets_dir.iterdir())
