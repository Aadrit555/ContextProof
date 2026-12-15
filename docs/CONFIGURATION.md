# Configuration Reference

ContextProof uses strict YAML configuration (`extra="forbid"`). Unknown keys fail validation.

- `project`: `name`, `version`
- `suite`: `path` (JSONL suite), `corpus_dir` (directory containing `manifest.json` or source JSON files)
- `model`: `provider` (`openai-compatible`), `base_url`, `model`, `api_key_env`, `tokenizer` (`tiktoken:<encoding>` or `hf:<model>`), `context_limit`, `timeout_seconds`, `verify_tls`, `generation` (`temperature`, `max_tokens`, `top_p`)
- `experiment`: `profile` (`pr-smoke`, `extended`, `rope-yarn`), `lengths` (`(0, 1]`), `positions` (`[0, 1]`), `fillers` (`neutral`, `competitive`), `seed`, `max_cases`
- `application`: `enabled`, `url`, `method`, `request_template`, `answer_json_pointer`, `evidence_ids_json_pointer`, `allowed_hosts`, `allow_private_networks`
- `comparison`: `baseline_path`, `expected_changes`
- `gate`: `require_complete_coverage`, `fail_on_critical_case_regression`, `min_answer_accuracy`, `max_accuracy_drop`, `max_evidence_recall_drop`, `max_unsupported_answer_rate`, `per_family_min_accuracy`
- `report`: `output_dir`, `html`, `json`, `junit`, `redact_raw_responses`
