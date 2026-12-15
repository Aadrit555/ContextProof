# Known Limitations (V1)

- The bundled 15-case suite is a regression screen, not a universal long-context benchmark.
- ContextProof measures observed endpoint behavior, not internal attention weights or kernel correctness.
- RoPE/YaRN comparisons are only as controlled as the underlying model checkpoints, tokenizers, and serving metadata allow.
- Black-box endpoints that omit source IDs receive `unavailable` for evidence precision/recall.
- Deterministic graders are only as sound as their gold contracts and normalization rules.
- Estimated monetary cost requires user-configured dated pricing and server-reported token usage.
