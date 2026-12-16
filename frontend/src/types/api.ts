export type NavSection =
  | "overview"
  | "runs"
  | "suites"
  | "baselines"
  | "targets"
  | "settings";

export type VerdictStatus = "PASS" | "BLOCK" | "INCONCLUSIVE" | "ERROR";

export interface HealthResponse {
  status: string;
  version: string;
  grader_version: string;
  schema_version: string;
  project: { name: string; version: number };
  config_path: string;
  suite_count: number;
  corpus_count: number;
  tokenizer: { backend: string; name: string; revision: string | null; vocab_size: number | null };
  api_key_env: string;
  api_key_set: boolean;
  warnings: string[];
}

export interface RunSummaryItem {
  run_id: string;
  created_at: string;
  completed_at: string | null;
  status: string;
  model_id: string;
  verdict: VerdictStatus | null;
  exit_code: number | null;
  coverage_ratio: number | null;
  total_planned: number | null;
  total_completed: number | null;
  total_errors: number | null;
  answer_accuracy: number | null;
  regressions_count: number;
  critical_regressions_count: number;
}

export interface RatioMetric {
  numerator: number;
  denominator: number;
  value: number | null;
}

export interface SliceMetric {
  total: number;
  completed: number;
  errors: number;
  passed: number;
  accuracy: number | null;
  evidence_recall: number | null;
}

export interface VariantResultItem {
  run_id: string;
  variant_key: string;
  case_id: string;
  task_family: string;
  severity: string;
  gold_contract_hash: string;
  target_tokens: number;
  actual_context_tokens: number;
  local_total_input_tokens: number;
  token_safety_margin: number;
  safety_margin_tokens: number;
  effective_input_tokens: number;
  remaining_capacity_tokens: number | null;
  server_input_tokens: number | null;
  server_output_tokens: number | null;
  length_ratio: number;
  requested_position: number;
  actual_positions: number[];
  filler_profile: string;
  is_no_evidence_control: boolean;
  execution_error: string | null;
  raw_answer: string | null;
  returned_evidence_ids: string[] | null;
  retrieved_evidence_ids: string[] | null;
  latency_ms: number | null;
  answer_grade: {
    passed: boolean;
    score: number;
    reason: string;
    normalized_actual: unknown;
    normalized_expected: unknown;
  } | null;
  format_grade: { passed: boolean; reason: string } | null;
  evidence_grade: {
    available: boolean;
    precision: number | null;
    recall: number | null;
    exact_set: boolean | null;
    missing_ids: string[];
    extra_ids: string[];
  } | null;
  retrieval_grade: {
    available: boolean;
    precision: number | null;
    recall: number | null;
    exact_set: boolean | null;
  } | null;
  abstention_grade: {
    applicable: boolean;
    correct_abstention: boolean;
    unsupported_answer: boolean;
    false_refusal: boolean;
    reason: string;
  } | null;
  timestamp: string;
}

export interface AttemptItem {
  attempt_id: string;
  run_id: string;
  variant_key: string;
  attempt_number: number;
  target_kind: string;
  endpoint_identity: string;
  status_code: number | null;
  success: boolean;
  error_type: string | null;
  error_message: string | null;
  retry_reason: string | null;
  elapsed_ms: number;
  timestamp: string;
}

export interface RunPlanData {
  plan_id: string;
  profile_name: string;
  created_at: string;
  model_context_limit: number;
  output_reserve_tokens: number;
  token_safety_margin: number;
  total_requests: number;
  estimated_input_tokens: number;
  safety_margin_tokens: number;
  effective_estimated_input_tokens: number;
  max_variant_raw_input_tokens: number;
  max_variant_margin_tokens: number;
  max_variant_effective_input_tokens: number;
  min_remaining_capacity_tokens: number;
  preflight_warnings: string[];
  estimated_output_tokens: number;
  estimated_cost_usd: number | null;
}

export interface RunDetailResponse {
  manifest: {
    run_id: string;
    schema_version: string;
    grader_version: string;
    created_at: string;
    completed_at: string | null;
    status: string;
    config_hash: string;
    suite_hash: string;
    corpus_hash: string;
    model_id: string;
    tokenizer: { backend: string; name: string; revision: string | null };
    context_limit: number | null;
    endpoint_identity: string;
    target_mode: string;
  };
  plan: RunPlanData;
  metrics: {
    total_planned: number;
    total_completed: number;
    total_errors: number;
    coverage_ratio: number;
    answer_accuracy: RatioMetric;
    format_validity: RatioMetric;
    evidence_precision: number | null;
    evidence_recall: number | null;
    retrieval_recall: number | null;
    correct_abstention_rate: RatioMetric;
    unsupported_answer_rate: RatioMetric;
    false_refusal_rate: RatioMetric;
    latency_p50_ms: number | null;
    latency_p95_ms: number | null;
    total_local_input_tokens: number;
    token_safety_margin: number;
    total_safety_margin_tokens: number;
    total_effective_input_tokens: number;
    model_context_limit: number | null;
    min_remaining_capacity_tokens: number | null;
    total_server_input_tokens: number | null;
    total_server_output_tokens: number | null;
    estimated_cost_usd: number | null;
    by_task_family: Record<string, SliceMetric>;
    by_position: Record<string, SliceMetric>;
    by_length_ratio: Record<string, SliceMetric>;
    by_filler: Record<string, SliceMetric>;
  };
  comparison: ComparisonData | null;
  verdict: {
    status: VerdictStatus;
    exit_code: number;
    policy_version: string;
    grader_version: string;
    reason_codes: string[];
    reasons: string[];
    advisory_mode: boolean;
  };
  results: VariantResultItem[];
  attempts: AttemptItem[];
  artifacts: Record<string, boolean>;
}

export interface ComparisonData {
  compatible: boolean;
  incompatibility_reasons: string[];
  baseline_run_id: string | null;
  candidate_run_id: string;
  paired_count: number;
  unmatched_baseline_count: number;
  unmatched_candidate_count: number;
  accuracy_delta: number | null;
  evidence_recall_delta: number | null;
  regressions: {
    variant_key: string;
    case_id: string;
    baseline_passed: boolean | null;
    candidate_passed: boolean | null;
    regressed: boolean;
    improved: boolean;
    latency_delta_ms: number | null;
  }[];
  critical_regressions: string[];
}

export interface SuiteCaseItem {
  case_id: string;
  task_family: string;
  question: string;
  answerable: boolean;
  answer_contract: {
    type: string;
    value: unknown;
    aliases: string[];
    normalization: string;
  };
  required_evidence_ids: string[];
  source_ids: string[];
  severity: string;
  tags: string[];
}

export interface SourceDocItem {
  source_id: string;
  title: string;
  content: string;
  content_hash: string;
  effective_date: string | null;
  revision: string | null;
  evidence_blocks: Record<string, string>;
}

export interface BaselineItem {
  name: string;
  path: string;
  manifest: RunDetailResponse["manifest"];
  metrics: RunDetailResponse["metrics"];
  results_count: number;
}
