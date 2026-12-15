# Scoring & Verdicts

ContextProof uses deterministic rule-based graders only (no LLM-as-a-judge in the release gate).

## Answer Contracts
- `string_exact`, `enum`, `integer`, `decimal` (with `tolerance`), `date` (ISO-8601), `set`/`list`, `json_schema`.
- Normalization is declared per contract (`none`, `trim`, `casefold_trim`, `alnum_casefold`, `date_iso`).

## Evidence & Abstention
- Evidence precision/recall/exact-set are computed only when the target returns evidence IDs; otherwise marked `unavailable`.
- Unanswerable cases track `correct_abstention_rate`, `unsupported_answer_rate`, and `false_refusal_rate`.

## Gate Verdicts & Exit Codes
- `PASS` (`0`): Coverage complete, compatible baseline (if any), all thresholds pass.
- `BLOCK` (`1`): Quality floor or regression threshold violated.
- `INCONCLUSIVE` (`2`): Incomplete coverage or missing/incompatible baseline.
- `ERROR` (`3`): Transport or internal execution failure prevented valid evaluation.
