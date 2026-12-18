"""Canonical Pydantic v2 data models for ContextProof."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class VerdictStatus(StrEnum):
    PASS = "PASS"
    BLOCK = "BLOCK"
    INCONCLUSIVE = "INCONCLUSIVE"
    ERROR = "ERROR"

    @property
    def exit_code(self) -> int:
        return {
            VerdictStatus.PASS: 0,
            VerdictStatus.BLOCK: 1,
            VerdictStatus.INCONCLUSIVE: 2,
            VerdictStatus.ERROR: 3,
        }[self]


class RunStatus(StrEnum):
    PLANNED = "planned"
    RUNNING = "running"
    STOPPING = "stopping"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"
    FAILED = "failed"


class ExecutionMode(StrEnum):
    CONTEXT_STRESS = "context_stress"
    APPLICATION_EVAL = "application_eval"
    AGENT_EVAL = "agent_eval"


class IsolationTier(StrEnum):
    CONTAINER_ISOLATED = "container_isolated"
    WORKSPACE_RESTRICTED = "workspace_restricted"
    UNSAFE_UNISOLATED = "unsafe_unisolated"


class CaseStatus(StrEnum):
    APPROVED = "approved"
    DRAFT = "draft"


class TaskFamily(StrEnum):
    SINGLE_FACT = "single_fact"
    MULTI_HOP = "multi_hop"
    REVISION_CONFLICT = "revision_conflict"
    DISTRACTOR_COMPETITION = "distractor_competition"
    ABSTENTION = "abstention"


class AnswerContractType(StrEnum):
    STRING_EXACT = "string_exact"
    INTEGER = "integer"
    DECIMAL = "decimal"
    DATE = "date"
    ENUM = "enum"
    SET = "set"
    LIST = "list"
    JSON_SCHEMA = "json_schema"


class NormalizationMode(StrEnum):
    NONE = "none"
    TRIM = "trim"
    CASEFOLD_TRIM = "casefold_trim"
    ALNUM_CASEFOLD = "alnum_casefold"
    DATE_ISO = "date_iso"


class FillerProfile(StrEnum):
    NEUTRAL = "neutral"
    COMPETITIVE = "competitive"


class ProvenanceLevel(StrEnum):
    DECLARED = "declared"
    LOCALLY_VERIFIED = "locally_verified"
    ENDPOINT_REPORTED = "endpoint_reported"
    RUNTIME_INSTRUMENTED = "runtime_instrumented"


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AnswerContract(BaseModel):
    type: AnswerContractType
    value: Any = None
    aliases: list[str] = Field(default_factory=list)
    allowed_values: list[str] = Field(default_factory=list)
    tolerance: float = 0.0
    ordered: bool = False
    json_schema: dict[str, Any] | None = None
    normalization: NormalizationMode = NormalizationMode.CASEFOLD_TRIM
    abstention_phrases: list[str] = Field(
        default_factory=lambda: [
            "insufficient evidence",
            "cannot be determined",
            "not provided",
            "not mentioned",
            "unknown",
            "cannot answer",
            "no evidence",
        ]
    )


class RevisionRule(BaseModel):
    strategy: str = "latest_approved_revision"
    date_field: str = "effective_date"


class AgentTaskSpec(BaseModel):
    """Structured task and safety contract for agent evaluation suites."""

    turns: list[str] = Field(default_factory=list)
    expected_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    tool_argument_schemas: dict[str, dict[str, Any]] = Field(default_factory=dict)
    max_turns: int = 12
    max_wall_seconds: float = 120.0
    isolation_tier: IsolationTier = IsolationTier.WORKSPACE_RESTRICTED
    session_group: str | None = None
    workspace_fixtures: dict[str, str] = Field(default_factory=dict)
    expected_files: dict[str, str] = Field(default_factory=dict)
    allow_approval_prompt: bool = False


class ToolCallRecord(BaseModel):
    """Normalized observable tool invocation extracted from session transcript or SSE."""

    tool_name: str
    arguments: dict[str, Any] | str | None = None
    output: str | None = None
    output_truncated: bool = False
    duration_ms: float | None = None
    is_error: bool = False
    call_id: str | None = None
    seq: int = 0


class AgentTraceSummary(BaseModel):
    """Authoritative post-run observable trace collected from an agent runtime."""

    remote_run_id: str | None = None
    session_id: str | None = None
    terminal_status: str = "completed"
    turn_count: int = 0
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    subagent_count: int = 0
    approvals_requested: int = 0
    approvals_denied: int = 0
    trace_completeness: Literal["full", "partial", "unavailable"] = "unavailable"
    truncation_detected: bool = False
    notes: list[str] = Field(default_factory=list)


class TestCase(BaseModel):
    __test__ = False
    case_id: str
    task_family: TaskFamily
    question: str
    answerable: bool
    answer_contract: AnswerContract
    strict_numeric: bool = False
    status: CaseStatus = CaseStatus.APPROVED
    draft_metadata: dict[str, Any] | None = None
    agent_spec: AgentTaskSpec | None = None
    required_evidence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    revision_rule: RevisionRule | None = None
    severity: Severity = Severity.MEDIUM
    tags: list[str] = Field(default_factory=list)
    system_template: str | None = None
    query_template: str | None = None
    include_no_evidence_control: bool = False


class SourceDocument(BaseModel):
    source_id: str
    title: str
    content: str
    content_hash: str
    effective_date: str | None = None
    revision: str | None = None
    evidence_blocks: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TokenizerIdentity(BaseModel):
    backend: str
    name: str
    revision: str | None = None
    vocab_size: int | None = None


class EvidenceSpan(BaseModel):
    evidence_id: str
    source_id: str
    start_token: int
    end_token: int
    actual_relative_position: float


class BuiltContext(BaseModel):
    rendered_context: str
    system_prompt: str
    user_prompt: str
    target_tokens: int
    actual_context_tokens: int
    total_input_tokens: int
    token_safety_margin: float = 0.0
    safety_margin_tokens: int = 0
    effective_input_tokens: int = 0
    remaining_capacity_tokens: int = 0
    output_reserve_tokens: int
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    requested_position: float
    filler_profile: FillerProfile
    filler_tokens: int
    truncated: bool = False
    is_no_evidence_control: bool = False
    tokenizer: TokenizerIdentity


class PlannedVariant(BaseModel):
    variant_key: str
    case_id: str
    task_family: TaskFamily
    gold_contract_hash: str
    target_tokens: int
    estimated_prompt_tokens: int = 0
    safety_margin_tokens: int = 0
    effective_input_tokens: int = 0
    remaining_capacity_tokens: int = 0
    length_ratio: float
    position: float
    filler_profile: FillerProfile
    is_no_evidence_control: bool = False
    positional_profile_name: str | None = None
    trial_index: int = 1
    execution_mode: ExecutionMode = ExecutionMode.CONTEXT_STRESS


class RunPlan(BaseModel):
    plan_id: str
    profile_name: str
    created_at: str
    config_hash: str
    suite_hash: str
    corpus_hash: str
    tokenizer: TokenizerIdentity
    model_context_limit: int
    output_reserve_tokens: int = 0
    token_safety_margin: float = 0.0
    variants: list[PlannedVariant]
    total_requests: int
    estimated_input_tokens: int
    safety_margin_tokens: int = 0
    effective_estimated_input_tokens: int = 0
    max_variant_raw_input_tokens: int = 0
    max_variant_margin_tokens: int = 0
    max_variant_effective_input_tokens: int = 0
    min_remaining_capacity_tokens: int = 0
    preflight_warnings: list[str] = Field(default_factory=list)
    estimated_output_tokens: int
    estimated_cost_usd: float | None = None


class AttemptRecord(BaseModel):
    attempt_id: str
    run_id: str
    variant_key: str
    attempt_number: int
    target_kind: str
    endpoint_identity: str
    status_code: int | None = None
    success: bool
    error_type: str | None = None
    error_message: str | None = None
    retry_reason: str | None = None
    elapsed_ms: float
    timestamp: str


class AnswerGrade(BaseModel):
    passed: bool
    score: float
    reason: str
    normalized_actual: Any = None
    normalized_expected: Any = None


class FormatGrade(BaseModel):
    passed: bool
    reason: str


class EvidenceGrade(BaseModel):
    available: bool
    precision: float | None = None
    recall: float | None = None
    exact_set: bool | None = None
    missing_ids: list[str] = Field(default_factory=list)
    extra_ids: list[str] = Field(default_factory=list)


class AbstentionGrade(BaseModel):
    applicable: bool
    correct_abstention: bool = False
    unsupported_answer: bool = False
    false_refusal: bool = False
    reason: str = ""


class VariantResult(BaseModel):
    run_id: str
    variant_key: str
    case_id: str
    task_family: TaskFamily
    severity: Severity
    gold_contract_hash: str
    target_tokens: int
    actual_context_tokens: int
    local_total_input_tokens: int
    token_safety_margin: float = 0.0
    safety_margin_tokens: int = 0
    effective_input_tokens: int = 0
    remaining_capacity_tokens: int | None = None
    server_input_tokens: int | None = None
    server_output_tokens: int | None = None
    length_ratio: float
    requested_position: float
    actual_positions: list[float] = Field(default_factory=list)
    filler_profile: FillerProfile
    is_no_evidence_control: bool = False
    positional_profile_name: str | None = None
    trial_index: int = 1
    execution_mode: ExecutionMode = ExecutionMode.CONTEXT_STRESS
    served_provider: str | None = None
    served_model: str | None = None
    route_source: str | None = None
    agent_trace: AgentTraceSummary | None = None
    tool_policy_passed: bool | None = None
    tool_policy_reasons: list[str] = Field(default_factory=list)
    execution_error: str | None = None
    raw_answer: str | None = None
    returned_evidence_ids: list[str] | None = None
    retrieved_evidence_ids: list[str] | None = None
    latency_ms: float | None = None
    answer_grade: AnswerGrade | None = None
    format_grade: FormatGrade | None = None
    evidence_grade: EvidenceGrade | None = None
    retrieval_grade: EvidenceGrade | None = None
    abstention_grade: AbstentionGrade | None = None
    timestamp: str


class RatioMetric(BaseModel):
    numerator: int
    denominator: int
    value: float | None

    @classmethod
    def from_counts(cls, numerator: int, denominator: int) -> RatioMetric:
        val = (numerator / denominator) if denominator > 0 else None
        return cls(numerator=numerator, denominator=denominator, value=val)


class AggregatedMetrics(BaseModel):
    total_planned: int
    total_completed: int
    total_errors: int
    coverage_ratio: float
    answer_accuracy: RatioMetric
    format_validity: RatioMetric
    evidence_precision: float | None = None
    evidence_recall: float | None = None
    evidence_exact_rate: RatioMetric | None = None
    retrieval_recall: float | None = None
    unavailable_evidence_count: int = 0
    correct_abstention_rate: RatioMetric
    unsupported_answer_rate: RatioMetric
    false_refusal_rate: RatioMetric
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    total_local_input_tokens: int
    token_safety_margin: float = 0.0
    total_safety_margin_tokens: int = 0
    total_effective_input_tokens: int = 0
    model_context_limit: int | None = None
    min_remaining_capacity_tokens: int | None = None
    total_server_input_tokens: int | None = None
    total_server_output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    pass_at_k_rate: RatioMetric | None = None
    flake_rate: RatioMetric | None = None
    tool_policy_pass_rate: RatioMetric | None = None
    by_task_family: dict[str, dict[str, Any]] = Field(default_factory=dict)
    by_position: dict[str, dict[str, Any]] = Field(default_factory=dict)
    by_length_ratio: dict[str, dict[str, Any]] = Field(default_factory=dict)
    by_filler: dict[str, dict[str, Any]] = Field(default_factory=dict)


class PairedDelta(BaseModel):
    variant_key: str
    case_id: str
    baseline_passed: bool | None
    candidate_passed: bool | None
    regressed: bool
    improved: bool
    baseline_evidence_recall: float | None = None
    candidate_evidence_recall: float | None = None
    latency_delta_ms: float | None = None


class FamilyComparisonDelta(BaseModel):
    family: str
    paired_count: int = 0
    baseline_accuracy: float | None = None
    candidate_accuracy: float | None = None
    accuracy_delta: float | None = None
    regressed_count: int = 0
    improved_count: int = 0


class ComparisonSummary(BaseModel):
    compatible: bool
    incompatibility_reasons: list[str] = Field(default_factory=list)
    baseline_run_id: str | None = None
    candidate_run_id: str
    paired_count: int = 0
    unmatched_baseline_count: int = 0
    unmatched_candidate_count: int = 0
    accuracy_delta: float | None = None
    evidence_recall_delta: float | None = None
    per_family_deltas: dict[str, FamilyComparisonDelta] = Field(default_factory=dict)
    regressions: list[PairedDelta] = Field(default_factory=list)
    critical_regressions: list[str] = Field(default_factory=list)


class Verdict(BaseModel):
    status: VerdictStatus
    exit_code: int
    policy_version: str = "1.0"
    grader_version: str = "0.1.0"
    reason_codes: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    advisory_mode: bool = False


class RunManifest(BaseModel):
    run_id: str
    schema_version: str = "1.0"
    grader_version: str = "0.1.0"
    created_at: str
    completed_at: str | None = None
    status: RunStatus
    config_hash: str
    suite_hash: str
    corpus_hash: str
    model_id: str
    model_revision: str | None = None
    tokenizer: TokenizerIdentity
    context_limit: int | None = None
    endpoint_identity: str
    positional_profile_name: str | None = None
    positional_provenance: ProvenanceLevel = ProvenanceLevel.DECLARED
    positional_metadata: dict[str, Any] = Field(default_factory=dict)
    generation_params: dict[str, Any] = Field(default_factory=dict)
    target_mode: str = "reader"
    execution_mode: ExecutionMode = ExecutionMode.CONTEXT_STRESS
    isolation_tier: IsolationTier | None = None
    prompt_template_hash: str | None = None
    served_provider: str | None = None
    served_model: str | None = None
    route_source: str | None = None
