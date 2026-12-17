"""Integration tests for FastAPI loopback control plane, auth, SSE, and run supervision."""

from __future__ import annotations

import os
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from contextproof.api import create_app
from contextproof.targets.openai_compatible import OpenAICompatibleTarget


def _setup_mini_project(tmp_path: Path) -> Path:
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.json").write_text(
        '[{"source_id": "s1", "content": "Timeout is 45 seconds.", '
        '"evidence_blocks": {"e1": "Timeout is 45 seconds."}}]',
        encoding="utf-8",
    )
    (tmp_path / "suite.jsonl").write_text(
        '{"case_id":"SF-1","task_family":"single_fact","question":"What is timeout?",'
        '"answerable":true,"answer_contract":{"type":"integer","value":45},'
        '"required_evidence_ids":["e1"],"source_ids":["s1"]}\n',
        encoding="utf-8",
    )
    cfg = tmp_path / "contextproof.yaml"
    cfg.write_text(
        "project:\n  name: api-test\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: http://127.0.0.1:9999/v1\n  model: mock-m\n  context_limit: 2048\n"
        "experiment:\n  profile: pr-smoke\n  lengths: [0.50]\n  positions: [0.50]\n  fillers: [neutral]\n"
        "report:\n  output_dir: ./artifacts\n",
        encoding="utf-8",
    )
    return cfg


def test_api_loopback_auth_origin_and_full_run(tmp_path: Path, monkeypatch) -> None:
    cfg_path = _setup_mini_project(tmp_path)
    app = create_app(default_config=cfg_path, launch_token="secret-launch-tok")

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "45"}}],
                "usage": {"prompt_tokens": 500, "completion_tokens": 2},
            },
        )

    orig_init = OpenAICompatibleTarget.__init__

    def patched_init(self, config, **_kwargs):
        orig_init(self, config, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(OpenAICompatibleTarget, "__init__", patched_init)
    os.environ["CONTEXTPROOF_API_KEY"] = "test-key"

    try:
        with TestClient(app) as client:
            # 1. Health is unauthenticated
            h = client.get("/api/health")
            assert h.status_code == 200
            assert h.json()["status"] == "ok"
            assert h.json()["ui_bundled"] is True
            assert client.get("/").status_code == 200

            # 2. Missing bearer -> 401
            unauth = client.get("/api/runs")
            assert unauth.status_code == 401

            # 3. Cross-origin from untrusted site -> 403
            evil = client.get(
                "/api/runs",
                headers={
                    "Authorization": "Bearer secret-launch-tok",
                    "Origin": "https://evil.example",
                },
            )
            assert evil.status_code == 403

            auth_hdr = {
                "Authorization": "Bearer secret-launch-tok",
                "Origin": "http://127.0.0.1:8765",
            }

            # 4. Preflight /api/plan (uses config lengths=[0.50], positions=[0.50])
            p = client.post(
                "/api/plan",
                json={"config_path": str(cfg_path)},
                headers=auth_hdr,
            )
            assert p.status_code == 200
            assert p.json()["plan"]["total_requests"] == 1
            assert "contextproof run" in p.json()["cli_command"]

            # 5. Start background run -> SSE stream -> poll -> baseline save
            start = client.post(
                "/api/runs",
                json={"config_path": str(cfg_path)},
                headers=auth_hdr,
            )
            assert start.status_code == 200
            job_id = start.json()["job_id"]

            sse_lines: list[str] = []
            with client.stream(
                "GET", f"/api/jobs/{job_id}/events?token=secret-launch-tok"
            ) as stream:
                for line in stream.iter_lines():
                    if line:
                        sse_lines.append(line)
                    if "event: done" in line:
                        break
            assert any("run.finished" in ln for ln in sse_lines)

            run_id = None
            for _ in range(50):
                st = client.get(f"/api/jobs/{job_id}", headers=auth_hdr).json()
                if st["status"] == "completed":
                    run_id = st["run_id"]
                    break
                time.sleep(0.05)
            assert run_id is not None

            detail = client.get(f"/api/runs/{run_id}", headers=auth_hdr)
            assert detail.status_code == 200
            assert detail.json()["verdict"]["status"] == "PASS"

            base = client.post(
                "/api/baselines/save",
                json={"config_path": str(cfg_path), "run_id": run_id, "name": "main"},
                headers=auth_hdr,
            )
            assert base.status_code == 200
            assert Path(base.json()["baseline_path"]).exists()

            cred_calls: list[tuple[str, str, str]] = []
            monkeypatch.setattr(
                "contextproof.api.store_credential",
                lambda svc, acct, sec: (cred_calls.append((svc, acct, sec)) or True),
            )
            cred = client.post(
                "/api/credentials",
                json={"service_name": "contextproof", "account": "HERMES_KEY", "secret": "s3cr3t"},
                headers=auth_hdr,
            )
            assert cred.status_code == 200
            assert cred.json() == {"stored_in_keyring": True, "account": "HERMES_KEY"}
            assert cred_calls == [("contextproof", "HERMES_KEY", "s3cr3t")]

            stop_missing = client.post("/api/runs/missing-id/stop", headers=auth_hdr)
            assert stop_missing.status_code == 404

            stop_ok = client.post(f"/api/runs/{run_id}/stop", headers=auth_hdr)
            assert stop_ok.status_code == 200
            assert stop_ok.json() == {"run_id": run_id, "status": "stopping"}
    finally:
        os.environ.pop("CONTEXTPROOF_API_KEY", None)
