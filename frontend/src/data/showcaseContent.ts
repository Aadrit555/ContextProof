export const GITHUB_URL = "https://github.com/Aadrit555/ContextProof";
export const RELEASE_VERSION = "0.2.0";
export const RELEASE_TAG = "v0.2.0";
export const LAST_UPDATED = "Dec 18, 2026";
export const RELEASE_PAGE_URL = `${GITHUB_URL}/releases/tag/${RELEASE_TAG}`;
export const WHEEL_FILENAME = `contextproof-${RELEASE_VERSION}-py3-none-any.whl`;
export const SDIST_FILENAME = `contextproof-${RELEASE_VERSION}.tar.gz`;
export const SOURCE_ZIP_FILENAME = "ContextProof-main.zip";

export const WHEEL_DOWNLOAD_PATH = `/downloads/${WHEEL_FILENAME}`;
export const SDIST_DOWNLOAD_PATH = `/downloads/${SDIST_FILENAME}`;
export const SOURCE_ZIP_DOWNLOAD_PATH = `/downloads/${SOURCE_ZIP_FILENAME}`;

export const WHEEL_MIRROR_URL = `${GITHUB_URL}/releases/download/${RELEASE_TAG}/${WHEEL_FILENAME}`;
export const SDIST_MIRROR_URL = `${GITHUB_URL}/releases/download/${RELEASE_TAG}/${SDIST_FILENAME}`;
export const SOURCE_ZIP_MIRROR_URL = `${GITHUB_URL}/archive/refs/heads/main.zip`;

export const DOWNLOAD_ARTIFACTS = [
  {
    id: "wheel",
    badge: "RECOMMENDED · 175 KB",
    title: "Python Wheel (.whl)",
    filename: WHEEL_FILENAME,
    sizeBytes: 179610,
    sha256: "2e0856775d031384f8ebd12cdd82a4bc5fa35deea89b0b0fd066d38cc09bbe09",
    description:
      "Pre-built universal Python 3.11+ package including CLI, evaluation engine, Hermes adapter, and bundled local Web UI.",
    href: WHEEL_DOWNLOAD_PATH,
    mirrorHref: WHEEL_MIRROR_URL,
    buttonLabel: "Direct Download .whl",
    command: `pip install https://pascal.aadrit.space${WHEEL_DOWNLOAD_PATH}`,
  },
  {
    id: "sdist",
    badge: "SOURCE DIST · 2.7 MB",
    title: "Source Tarball (.tar.gz)",
    filename: SDIST_FILENAME,
    sizeBytes: 2815953,
    sha256: "66df3ab0c57df310580acaf50a102a81c5eaab78d8773ad38df75cf4d802785c",
    description:
      "Verified source distribution with pyproject metadata, test suite, examples, and full documentation.",
    href: SDIST_DOWNLOAD_PATH,
    mirrorHref: SDIST_MIRROR_URL,
    buttonLabel: "Direct Download .tar.gz",
    command: `pip install https://pascal.aadrit.space${SDIST_DOWNLOAD_PATH}`,
  },
  {
    id: "zip",
    badge: "REPOSITORY ARCHIVE",
    title: "Full Repo Bundle (.zip)",
    filename: SOURCE_ZIP_FILENAME,
    sizeBytes: null as number | null,
    sha256: null as string | null,
    description:
      "Complete GitHub repository archive containing starter suites, corpus manifests, CI workflows, and frontend source.",
    href: SOURCE_ZIP_DOWNLOAD_PATH,
    mirrorHref: SOURCE_ZIP_MIRROR_URL,
    buttonLabel: "Direct Download .zip",
    command: `pip install git+${GITHUB_URL}.git`,
  },
] as const;

export const HERO_COPY = {
  mission:
    "WE BUILT CONTEXTPROOF TO EXPOSE WHAT HAPPENS WHEN MODELS ARE ASKED TO REMEMBER MORE THAN THEY CAN RELIABLY HANDLE.",
  signature: "ContextProof",
  paragraphs: [
    "Long Context Does Not Guarantee Reliable Answers. Evidence Can Get Lost, Responses Can Drift, And Models Can Confidently Answer Questions They Should Have Refused.",
    "We Put Every Variant Under Pressure. Test, Compare, Diagnose, And Know Exactly When A Model Is No Longer Meeting Its Contract.",
  ] as const,
};

export const PILLARS = [
  {
    index: "01",
    title: "Controlled Variants",
    body: "Token-counted prompts vary context length, place evidence at 10% / 50% / 90%, and inject tagged neutral or competitive distractors.",
  },
  {
    index: "02",
    title: "Deterministic Contracts",
    body: "Rule-based graders score typed answers, JSON schemas, required evidence sets, and unanswerable abstentions, with zero LLM-judge drift.",
  },
  {
    index: "03",
    title: "Paired CI Gate",
    body: "Compare candidates against pinned baselines, evaluate RoPE vs. YaRN profiles, recover partial runs, and gate PRs with stable exit codes.",
  },
] as const;

export const VERDICTS = [
  { code: "0", label: "PASS", detail: "Complete coverage, compatible baseline, all thresholds met." },
  { code: "1", label: "BLOCK", detail: "Accuracy, evidence recall, abstention, or critical case regressed." },
  { code: "2", label: "INCONCLUSIVE", detail: "Incomplete coverage or missing / incompatible baseline." },
  { code: "3", label: "ERROR", detail: "Endpoint transport or runtime failure prevented evaluation." },
] as const;

export const HERO_SPLITFLAP_WORDS = [
  "EXPOSE DRIFT",
  "TEST CONTEXT",
  "GATE EXIT  0",
  "PIN BASELINE",
] as const;

export const EVALUATION_SCALE_TIERS = [
  {
    index: 0,
    tokens: 2048,
    label: "CTX  2048",
    profile: "pr-smoke 2K (RTX 3050 A)",
    marginPct: 8,
    effectiveTokens: 2212,
    positions: ["10%", "50%", "90%"],
    singleFactAcc: "100% SF-002 & ABS-001",
    midContextDip: "20% Ans · 83.3% Fmt",
    verdictHint: "BLOCK exit=1 (MH/REV 0%)",
    verifiedTarget: "Verified RTX 3050 A Run (Qwen/Qwen2.5-1.5B-Instruct · evaluate.md)",
    tokenDrift: "52,855 actual vs 50,408 est (+4.86%)",
    note: "Real 37-req pr-smoke run: 6/6 SF-002 & 6/6 ABS-001 ('Insufficient evidence.'), 0/24 Multi-Hop/Revision ceiling, p50 6.75s.",
  },
  {
    index: 1,
    tokens: 4096,
    label: "CTX  4096",
    profile: "pr-smoke 4K (RTX 3050 A)",
    marginPct: 8,
    effectiveTokens: 4424,
    positions: ["10%", "50%", "90%"],
    singleFactAcc: "83.3% (Qwen2-0.5B)",
    midContextDip: "8.3% @ 50% pos",
    verdictHint: "BLOCK exit=1 on abstention",
    verifiedTarget: "Verified RTX 3050 A Run (Qwen2-0.5B vs Qwen2.5-0.5B-Instruct)",
    tokenDrift: "105,867 actual vs 101,076 est (+4.74%)",
    note: "Measured real tiktoken +4.74% undercount (101,076 est vs 105,867 server tokens) safely inside 8% margin.",
  },
  {
    index: 2,
    tokens: 8192,
    label: "CTX  8192",
    profile: "pr-standard",
    marginPct: 8,
    effectiveTokens: 8847,
    positions: ["10%", "50%", "90%"],
    singleFactAcc: "Multi-hop Stress",
    midContextDip: "Distractor Competition",
    verdictHint: "Evidence Recall Contract",
    verifiedTarget: "Configured Profile Contract (pr-standard · neutral + competitive)",
    tokenDrift: "8% safety margin (+655 tok/req buffer)",
    note: "Competitive & neutral filler stress exposes retrieval failures hidden by single-fact prompts.",
  },
  {
    index: 3,
    tokens: 16384,
    label: "CTX 16384",
    profile: "example default",
    marginPct: 8,
    effectiveTokens: 17695,
    positions: ["10%", "50%", "90%"],
    singleFactAcc: "RoPE / YaRN Sweep",
    midContextDip: "94% Utilization Guard",
    verdictHint: "Preflight Capacity Check",
    verifiedTarget: "Bundled Spec (examples/contextproof.yaml · OpenAI-compatible)",
    tokenDrift: "90% utilization warn · 1,310 tok safety reserve",
    note: "Bundled examples/contextproof.yaml target limit with paired baseline comparison enabled.",
  },
  {
    index: 4,
    tokens: 32768,
    label: "CTX 32768",
    profile: "long-window",
    marginPct: 10,
    effectiveTokens: 36045,
    positions: ["10%", "50%", "90%"],
    singleFactAcc: "Deep Evidence Trace",
    midContextDip: "Abstention & Grounding",
    verdictHint: "INCONCLUSIVE on partial cov",
    verifiedTarget: "Long-Window Profile (--resume-failed + bounded retries)",
    tokenDrift: "10% safety margin (+3,277 tok/req buffer)",
    note: "Bounded reader retries and --resume-failed protect multi-minute long-context suites.",
  },
  {
    index: 5,
    tokens: 65536,
    label: "CTX 65536",
    profile: "frontier-contract",
    marginPct: 10,
    effectiveTokens: 72090,
    positions: ["10%", "50%", "90%"],
    singleFactAcc: "Full Matrix Contract",
    midContextDip: "Zero LLM-Judge Drift",
    verdictHint: "Deterministic PASS/BLOCK",
    verifiedTarget: "Frontier Contract Matrix (15 cases · JSON/JUnit/HTML)",
    tokenDrift: "10% safety margin (+6,554 tok/req buffer)",
    note: "Rule-based JSON Schema, ISO dates, strict numbers, and exact evidence ID verification.",
  },
] as const;

export const QUICKSTART_STEPS = [
  {
    step: "01",
    title: "Install",
    summary: "Install the v0.2.0 wheel directly via pip or clone from GitHub.",
    command: `pip install https://pascal.aadrit.space${WHEEL_DOWNLOAD_PATH}\n# or from source:\ngit clone ${GITHUB_URL}.git && cd ContextProof && pip install .`,
  },
  {
    step: "02",
    title: "Validate & Plan",
    summary: "Verify suite contracts, corpus SHA-256 hashes, and exact token budgets with zero API calls.",
    command:
      "contextproof validate --config examples/contextproof.yaml\ncontextproof plan --profile pr-smoke --config examples/contextproof.yaml",
  },
  {
    step: "03",
    title: "Run & Pin Baseline",
    summary: "Point to any OpenAI-compatible or HTTP app endpoint, run the smoke matrix, and save a baseline.",
    command:
      "export CONTEXTPROOF_BASE_URL=http://localhost:11434/v1\nexport CONTEXTPROOF_MODEL=qwen2.5:3b\nexport CONTEXTPROOF_API_KEY=ollama\ncontextproof run --profile pr-smoke --config examples/contextproof.yaml\ncontextproof baseline save --name main --config examples/contextproof.yaml",
  },
  {
    step: "04",
    title: "Compare & Resume",
    summary: "Gate future changes against the pinned baseline or recover interrupted runs without re-running completed variants.",
    command:
      "contextproof compare --baseline baselines/main.json --candidate artifacts/latest.json --config examples/contextproof.yaml\ncontextproof run --resume-failed --config examples/contextproof.yaml",
  },
] as const;

export const FAQ_ITEMS = [
  {
    id: "why-exit-codes",
    question: "Why does ContextProof enforce four separate CI exit codes (0, 1, 2, 3)?",
    answer:
      "Exit 0 (PASS) confirms quality contracts held; Exit 1 (BLOCK) flags real accuracy, evidence, or abstention regressions; Exit 2 (INCONCLUSIVE) prevents incomplete coverage or baseline drift from passing silently; Exit 3 (ERROR) isolates endpoint/transport failures.",
  },
  {
    id: "token-margin",
    question: "How does model.token_safety_margin prevent context-window overflow?",
    answer:
      "Proxy tokenizers such as tiktoken:cl100k_base can undercount native tokenizers (we measured +4.74% on Qwen2-0.5B and +4.86% on Qwen2.5-1.5B-Instruct). Configuring token_safety_margin (e.g. 0.08) inflates preflight estimates deterministically and warns above preflight_warn_utilization while still logging exact provider-reported usage.",
  },
  {
    id: "resume-failed",
    question: "Does contextproof run --resume-failed re-execute already passing variants?",
    answer:
      "No. Resuming validates suite, corpus, and config compatibility against the original manifest, skips valid completed variants, retries only failed or missing ones, preserves full attempt history, and deduplicates results.jsonl.",
  },
  {
    id: "hermes-agent",
    question: "How does ContextProof integrate with NousResearch Hermes Agent?",
    answer:
      "HermesAgentTarget negotiates /v1/capabilities automatically, routes multi-profile /p/<profile>/ paths, streams /v1/runs SSE previews, fetches full tool transcripts via /api/sessions/{id}/messages, enforces expected/forbidden tool policies, and checks local loopback gateways cleanly via contextproof targets discover.",
  },
  {
    id: "relative-paths",
    question: "How are relative paths like ../baselines/main.json resolved?",
    answer:
      "All paths inside contextproof.yaml resolve relative to the configuration file's own parent directory. Inside examples/contextproof.yaml, ../baselines/main.json resolves directly to baselines/main.json.",
  },
  {
    id: "rate-limits",
    question: "What rate limits and CORS rules apply to pascal.aadrit.space downloads?",
    answer:
      "Same-origin /downloads/* and /api/* routes enforce a 60 requests/min token bucket per client IP, emit X-RateLimit-* and RateLimit-Policy headers, return Retry-After on HTTP 429, and expose CORS headers via Access-Control-Allow-Origin: * (documented live at /api/docs).",
  },
] as const;
