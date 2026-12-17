export const GITHUB_URL = "https://github.com/Aadrit555/ContextProof";
export const RELEASE_VERSION = "0.2.0";
export const RELEASE_TAG = "v0.2.0";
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
