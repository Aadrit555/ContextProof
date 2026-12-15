# RoPE vs. YaRN Positional Comparison

ContextProof does not implement RoPE or YaRN kernels. It evaluates real serving endpoints configured with native/default RoPE vs. YaRN scaling under matched prompts, evidence, filler, and generation settings.

Configure two entries under `positional_profiles` in `contextproof.yaml`, then run:

```bash
contextproof positional-compare --config contextproof.yaml --profile rope-yarn
```

Provenance is labelled honestly (`declared`, `locally_verified`, `endpoint_reported`, `runtime_instrumented`). User-declared config is never reported as runtime-verified.
