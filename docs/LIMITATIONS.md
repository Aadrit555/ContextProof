# Known Limitations (V1)

- The bundled 15-case suite is a regression screen, not a universal long-context benchmark.
- ContextProof measures observed endpoint behavior, not internal attention weights or kernel correctness.
- Local `tiktoken` estimates are approximations when the target endpoint uses a different native tokenizer or hidden chat template; use `token_safety_margin` for preflight headroom and prefer server-reported usage when exposed.
- RoPE/YaRN comparisons are only as controlled as the underlying model checkpoints, tokenizers, and serving metadata allow.
- `positional-compare` runs do not currently support `--resume-failed`.
- Black-box endpoints that omit source IDs receive `unavailable` for evidence precision/recall and retrieval recall.
- Pre-request DNS resolution (`socket.getaddrinfo`) blocks static DNS-to-private-IP SSRF on `HttpApplicationTarget`, but dynamic DNS rebinding between validation and socket connection requires OS/network egress controls.
- Deterministic graders are only as sound as their gold contracts and normalization rules.
- Estimated monetary cost requires user-configured dated pricing and server-reported token usage.
