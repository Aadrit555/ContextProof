"""Unit tests for config loading, env resolution, corpus hashing, and suite validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from contextproof.config import load_config, resolve_env_refs, validate_config
from contextproof.corpus import hash_sources, load_source_manifest
from contextproof.errors import ConfigError, ValidationError
from contextproof.suite import load_suite, validate_suite

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_example_project_validates_cleanly() -> None:
    cfg_path = REPO_ROOT / "examples" / "contextproof.yaml"
    cfg = load_config(cfg_path)
    resolved, unresolved = resolve_env_refs(cfg, strict=False, env={})
    assert "CONTEXTPROOF_BASE_URL" in unresolved
    validate_config(resolved, base_dir=cfg_path.parent)
    corpus = load_source_manifest(cfg_path.parent / resolved.suite.corpus_dir)
    cases = load_suite(cfg_path.parent / resolved.suite.path)
    validate_suite(cases, corpus)
    assert len(cases) == 15
    assert len(hash_sources(corpus)) == 64


def test_strict_env_resolution_rejects_missing() -> None:
    cfg = load_config(REPO_ROOT / "examples" / "contextproof.yaml")
    with pytest.raises(ConfigError, match="CONTEXTPROOF_BASE_URL"):
        resolve_env_refs(cfg, strict=True, env={})


def test_unknown_config_key_rejected(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad.yaml"
    bad_cfg.write_text(
        "project:\n  name: x\nsuite:\n  path: s.jsonl\n  corpus_dir: c\n"
        "model:\n  base_url: http://x\n  model: m\nunknown_top_key: 1\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(bad_cfg)


def test_suite_rejects_unknown_source(tmp_path: Path) -> None:
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "manifest.json").write_text(
        '[{"source_id": "s1", "content": "hello", "evidence_blocks": {"e1": "hello"}}]',
        encoding="utf-8",
    )
    suite_file = tmp_path / "suite.jsonl"
    suite_file.write_text(
        '{"case_id":"C1","task_family":"single_fact","question":"q","answerable":true,'
        '"answer_contract":{"type":"string_exact","value":"hello"},'
        '"required_evidence_ids":["e1"],"source_ids":["missing-src"]}\n',
        encoding="utf-8",
    )
    corpus = load_source_manifest(corpus_dir)
    cases = load_suite(suite_file)
    with pytest.raises(ValidationError, match="unknown source_id"):
        validate_suite(cases, corpus)


def test_app_context_injection_warning(tmp_path: Path) -> None:
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.json").write_text(
        '[{"source_id": "s1", "content": "hello", "evidence_blocks": {"e1": "hello"}}]',
        encoding="utf-8",
    )
    (tmp_path / "suite.jsonl").write_text(
        '{"case_id":"C1","task_family":"single_fact","question":"q","answerable":true,'
        '"answer_contract":{"type":"string_exact","value":"hello"},'
        '"required_evidence_ids":["e1"],"source_ids":["s1"]}\n',
        encoding="utf-8",
    )
    (tmp_path / "tpl.json").write_text('{"question":"{{question}}","context":"{{context}}"}', encoding="utf-8")
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(
        "project:\n  name: x\nsuite:\n  path: ./suite.jsonl\n  corpus_dir: ./corpus\n"
        "model:\n  base_url: http://x\n  model: m\n"
        "application:\n  enabled: true\n  url: https://app.example.com/ask\n"
        "  request_template: ./tpl.json\n  accepts_injected_context: false\n",
        encoding="utf-8",
    )
    cfg = load_config(cfg_path)
    warnings = validate_config(cfg, base_dir=tmp_path)
    assert any("accepts_injected_context is false" in w for w in warnings)
    assert any("{{context}}" in w for w in warnings)
