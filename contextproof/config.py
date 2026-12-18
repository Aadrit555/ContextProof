"""Configuration loading, environment variable resolution, and validation."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from contextproof.errors import ConfigError
from contextproof.models import FillerProfile, IsolationTier, ProvenanceLevel, TaskFamily

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectConfig(StrictModel):
    name: str
    version: int = 1


class SuiteConfig(StrictModel):
    path: str
    corpus_dir: str


class GenerationConfig(StrictModel):
    temperature: float = 0.0
    max_tokens: int = 256
    top_p: float = 1.0


class ModelConfig(StrictModel):
    provider: str = "openai-compatible"
    base_url: str = "${CONTEXTPROOF_BASE_URL}"
    model: str = "${CONTEXTPROOF_MODEL}"
    model_revision: str | None = None
    api_key_env: str = "CONTEXTPROOF_API_KEY"
    tokenizer: str = "tiktoken:cl100k_base"
    tokenizer_revision: str | None = None
    context_limit: int = 16384
    timeout_seconds: float = 90.0
    max_retries: int = 2
    token_safety_margin: float = 0.0
    preflight_warn_utilization: float = 0.90
    max_response_bytes: int = 2_097_152
    verify_tls: bool = True
    allow_private_networks: bool = True
    generation: GenerationConfig = Field(default_factory=GenerationConfig)

    @model_validator(mode="after")
    def _check_model_bounds(self) -> ModelConfig:
        if not (0 <= self.max_retries <= 10):
            raise ValueError(f"max_retries must be in [0, 10], got {self.max_retries}")
        if not (0.0 <= self.token_safety_margin <= 0.5):
            raise ValueError(
                f"token_safety_margin must be in [0.0, 0.5], got {self.token_safety_margin}"
            )
        if not (0.0 < self.preflight_warn_utilization <= 1.0):
            raise ValueError(
                "preflight_warn_utilization must be in (0.0, 1.0], "
                f"got {self.preflight_warn_utilization}"
            )
        return self


class ExperimentConfig(StrictModel):
    profile: str = "pr-smoke"
    lengths: list[float] = Field(default_factory=lambda: [0.50, 0.85])
    positions: list[float] = Field(default_factory=lambda: [0.10, 0.50, 0.90])
    fillers: list[FillerProfile] = Field(default_factory=lambda: [FillerProfile.NEUTRAL])
    seed: int = 20261215
    max_cases: int | None = None
    concurrency: int = 1
    trials_per_variant: int = 1
    trial_pass_policy: Literal["all", "majority", "any"] = "all"

    @model_validator(mode="after")
    def _check_ranges(self) -> ExperimentConfig:
        for length in self.lengths:
            if not (0.0 < length <= 1.0):
                raise ValueError(f"Length ratio must be in (0, 1], got {length}")
        for pos in self.positions:
            if not (0.0 <= pos <= 1.0):
                raise ValueError(f"Position must be in [0, 1], got {pos}")
        if not self.fillers:
            raise ValueError("At least one filler profile is required")
        if not (1 <= self.concurrency <= 16):
            raise ValueError(f"concurrency must be in [1, 16], got {self.concurrency}")
        if not (1 <= self.trials_per_variant <= 10):
            raise ValueError(
                f"trials_per_variant must be in [1, 10], got {self.trials_per_variant}"
            )
        return self


class ApplicationConfig(StrictModel):
    enabled: bool = False
    url: str = "${CONTEXTPROOF_APP_URL}"
    method: str = "POST"
    request_template: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    auth_bearer_env: str | None = None
    answer_json_pointer: str = "/answer"
    evidence_ids_json_pointer: str | None = "/sources"
    retrieved_ids_json_pointer: str | None = None
    accepts_injected_context: bool = False
    allowed_hosts: list[str] = Field(default_factory=list)
    allow_private_networks: bool = False
    idempotency_key_header: str | None = None
    allow_post_retry: bool = False
    timeout_seconds: float = 60.0
    max_response_bytes: int = 2_097_152
    verify_tls: bool = True


class ComparisonConfig(StrictModel):
    baseline_path: str | None = None
    expected_changes: list[str] = Field(default_factory=list)


class HermesConfig(StrictModel):
    enabled: bool = False
    url: str = "http://127.0.0.1:8642"
    profile: str | None = None
    api_key_env: str = "HERMES_API_SERVER_KEY"
    model: str | None = None
    provider: str | None = None
    isolation_tier: IsolationTier = IsolationTier.WORKSPACE_RESTRICTED
    allow_unsafe_agent: bool = False
    approval_policy: Literal["deny", "interactive"] = "deny"
    max_turns: int = 12
    max_wall_seconds: float = 120.0
    max_cost_usd: float | None = None
    allow_private_networks: bool = True
    timeout_seconds: float = 120.0
    verify_tls: bool = True


class GateConfig(StrictModel):
    policy_version: str = "1.0"
    require_complete_coverage: bool = True
    require_evidence_ids: bool = False
    require_tool_policy: bool = True
    fail_on_critical_case_regression: bool = True
    require_baseline_or_floor: bool = False
    min_answer_accuracy: float | None = None
    min_format_validity: float | None = None
    min_abstention_rate: float | None = None
    max_accuracy_drop: float = 0.05
    max_family_accuracy_drop: float | None = 0.05
    max_evidence_recall_drop: float = 0.05
    max_unsupported_answer_rate: float | None = 0.0
    per_family_min_accuracy: dict[str, float] = Field(default_factory=dict)
    per_family_max_accuracy_drop: dict[str, float] = Field(default_factory=dict)
    advisory_mode: bool = False

    @model_validator(mode="after")
    def _check_gate_bounds(self) -> GateConfig:
        valid_families = {f.value for f in TaskFamily}
        unit_fields = {
            "min_answer_accuracy": self.min_answer_accuracy,
            "min_format_validity": self.min_format_validity,
            "min_abstention_rate": self.min_abstention_rate,
            "max_accuracy_drop": self.max_accuracy_drop,
            "max_family_accuracy_drop": self.max_family_accuracy_drop,
            "max_evidence_recall_drop": self.max_evidence_recall_drop,
            "max_unsupported_answer_rate": self.max_unsupported_answer_rate,
        }
        for name, val in unit_fields.items():
            if val is not None and not (0.0 <= val <= 1.0):
                raise ValueError(f"{name} must be in [0.0, 1.0], got {val}")

        for mapping_name, mapping in (
            ("per_family_min_accuracy", self.per_family_min_accuracy),
            ("per_family_max_accuracy_drop", self.per_family_max_accuracy_drop),
        ):
            for family, threshold in mapping.items():
                if family not in valid_families:
                    raise ValueError(
                        f"{mapping_name} contains unknown task_family '{family}'; "
                        f"expected one of {sorted(valid_families)}"
                    )
                if not (0.0 <= threshold <= 1.0):
                    raise ValueError(
                        f"{mapping_name}['{family}'] must be in [0.0, 1.0], got {threshold}"
                    )
        return self


class PricingConfig(StrictModel):
    effective_date: str
    input_per_1m_usd: float
    output_per_1m_usd: float


class PositionalProfileConfig(StrictModel):
    name: str
    rope_type: str = "native"
    base_url: str
    model: str
    model_revision: str | None = None
    api_key_env: str = "CONTEXTPROOF_API_KEY"
    tokenizer: str | None = None
    tokenizer_revision: str | None = None
    context_limit: int = 32768
    original_max_position_embeddings: int | None = None
    yarn_factor: float | None = None
    serving_backend: str = "vllm"
    serving_version: str | None = None
    launch_args: list[str] = Field(default_factory=list)
    provenance: ProvenanceLevel = ProvenanceLevel.DECLARED


class ReportConfig(StrictModel):
    output_dir: str = "./artifacts"
    html: bool = True
    json_report: bool = Field(default=True, alias="json")
    junit: bool = True
    redact_raw_responses: bool = False

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class ContextProofConfig(StrictModel):
    project: ProjectConfig
    suite: SuiteConfig
    model: ModelConfig
    experiment: ExperimentConfig = Field(default_factory=ExperimentConfig)
    application: ApplicationConfig = Field(default_factory=ApplicationConfig)
    hermes: HermesConfig = Field(default_factory=HermesConfig)
    comparison: ComparisonConfig = Field(default_factory=ComparisonConfig)
    gate: GateConfig = Field(default_factory=GateConfig)
    pricing: PricingConfig | None = None
    positional_profiles: dict[str, PositionalProfileConfig] = Field(default_factory=dict)
    report: ReportConfig = Field(default_factory=ReportConfig)


def _resolve_string(value: str, env: dict[str, str], unresolved: list[str]) -> str:
    def _sub(match: re.Match[str]) -> str:
        var = match.group(1)
        if var in env and env[var] != "":
            return env[var]
        unresolved.append(var)
        return match.group(0)

    return _ENV_PATTERN.sub(_sub, value)


def _walk_resolve(obj: Any, env: dict[str, str], unresolved: list[str]) -> Any:
    if isinstance(obj, str):
        return _resolve_string(obj, env, unresolved)
    if isinstance(obj, list):
        return [_walk_resolve(item, env, unresolved) for item in obj]
    if isinstance(obj, dict):
        return {k: _walk_resolve(v, env, unresolved) for k, v in obj.items()}
    return obj


def load_config(path: str | Path) -> ContextProofConfig:
    """Load and parse YAML config without resolving environment variables yet."""
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise ConfigError(f"Config file not found: {cfg_path}")
    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Malformed YAML in {cfg_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"Config root must be a mapping in {cfg_path}")
    try:
        return ContextProofConfig.model_validate(raw)
    except Exception as exc:
        raise ConfigError(f"Invalid config schema in {cfg_path}: {exc}") from exc


def resolve_env_refs(
    config: ContextProofConfig,
    *,
    strict: bool = False,
    env: dict[str, str] | None = None,
) -> tuple[ContextProofConfig, list[str]]:
    """Resolve ${VAR} placeholders in config; return resolved config and unresolved vars."""
    environ = dict(os.environ) if env is None else env
    unresolved: list[str] = []
    raw_dict = config.model_dump(by_alias=True)
    resolved_dict = _walk_resolve(raw_dict, environ, unresolved)
    unique_unresolved = sorted(set(unresolved))
    if strict and unique_unresolved:
        raise ConfigError(
            "Unresolved required environment variables: " + ", ".join(unique_unresolved)
        )
    return ContextProofConfig.model_validate(resolved_dict), unique_unresolved


def validate_config(
    config: ContextProofConfig,
    *,
    base_dir: Path | None = None,
    require_resolved_model: bool = False,
) -> list[str]:
    """Validate semantic config rules; return non-fatal warnings or raise ConfigError."""
    warnings: list[str] = []
    root = base_dir or Path.cwd()
    suite_path = root / config.suite.path
    corpus_dir = root / config.suite.corpus_dir
    if not suite_path.exists():
        raise ConfigError(f"Suite file not found: {suite_path}")
    if not corpus_dir.exists() or not corpus_dir.is_dir():
        raise ConfigError(f"Corpus directory not found: {corpus_dir}")

    if require_resolved_model:
        if _ENV_PATTERN.search(config.model.base_url):
            raise ConfigError("model.base_url contains unresolved environment reference")
        if _ENV_PATTERN.search(config.model.model):
            raise ConfigError("model.model contains unresolved environment reference")

    if config.application.enabled and config.hermes.enabled:
        raise ConfigError("application.enabled and hermes.enabled cannot both be true")

    if config.hermes.enabled and _ENV_PATTERN.search(config.hermes.url):
        if require_resolved_model:
            raise ConfigError("hermes.url contains unresolved environment reference")
        warnings.append("hermes.url contains unresolved environment reference")

    if (
        config.hermes.enabled
        and config.hermes.isolation_tier == IsolationTier.UNSAFE_UNISOLATED
        and not config.hermes.allow_unsafe_agent
    ):
        raise ConfigError(
            "hermes.isolation_tier='unsafe_unisolated' requires explicit allow_unsafe_agent: true"
        )

    if config.application.enabled and _ENV_PATTERN.search(config.application.url):
        if require_resolved_model:
            raise ConfigError("application.url contains unresolved environment reference")
        warnings.append("application.url contains unresolved environment reference")

    if config.application.enabled and not config.application.accepts_injected_context:
        warnings.append(
            "application.accepts_injected_context is false: controlled context will not be forwarded."
        )
        if config.application.request_template:
            tpl_path = root / config.application.request_template
            if tpl_path.exists() and "{{context}}" in tpl_path.read_text(encoding="utf-8"):
                warnings.append(
                    "application.request_template contains {{context}} which will be sent empty "
                    "while accepts_injected_context is false."
                )

    if config.model.context_limit < 512:
        raise ConfigError("model.context_limit must be at least 512 tokens")

    if config.model.generation.max_tokens >= config.model.context_limit:
        raise ConfigError(
            "model.generation.max_tokens must be smaller than model.context_limit"
        )

    return warnings


def hash_config(config: ContextProofConfig) -> str:
    """Deterministic SHA-256 hash of configuration excluding secret values."""
    payload = config.model_dump(by_alias=True)
    app = payload.get("application")
    if isinstance(app, dict) and isinstance(app.get("headers"), dict):
        app["headers"] = {
            k: ("***" if any(s in k.lower() for s in ("auth", "key", "token", "secret")) else v)
            for k, v in app["headers"].items()
        }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
