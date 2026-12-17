import { useCallback, useEffect, useRef, useState } from "react";

type Tab = "targets" | "preflight" | "runs";

interface DiscoveredTarget {
  kind: string;
  url: string;
  status: string;
  auth_required: boolean;
  models: string[];
  notes: string[];
}

interface RunSummaryRow {
  run_id: string;
  created_at: string;
  status: string;
  model_id: string;
  execution_mode: string | null;
  profile_name: string | null;
  served_model: string | null;
}

function readTokenFromHash(): string {
  const hash = window.location.hash || "";
  const m = hash.match(/token=([^&]+)/);
  if (m) {
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    return decodeURIComponent(m[1]);
  }
  return "";
}

export default function App() {
  const tokenRef = useRef<string>(readTokenFromHash());
  const [tab, setTab] = useState<Tab>("targets");
  const [configPath, setConfigPath] = useState("examples/contextproof.yaml");
  const [profile, setProfile] = useState("pr-smoke");
  const [targets, setTargets] = useState<DiscoveredTarget[]>([]);
  const [hermesPreview, setHermesPreview] = useState("");
  const [planResult, setPlanResult] = useState<any>(null);
  const [runs, setRuns] = useState<RunSummaryRow[]>([]);
  const [selectedRun, setSelectedRun] = useState<any>(null);
  const [liveEvents, setLiveEvents] = useState<any[]>([]);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [baselineSaved, setBaselineSaved] = useState<string | null>(null);
  const [credAccount, setCredAccount] = useState("CONTEXTPROOF_API_KEY");
  const [credSecret, setCredSecret] = useState("");
  const [showSecret, setShowSecret] = useState(false);
  const [credStatus, setCredStatus] = useState<string | null>(null);

  const apiFetch = useCallback(async (path: string, init: RequestInit = {}) => {
    setErrorMsg(null);
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(init.headers as Record<string, string>),
    };
    if (tokenRef.current) {
      headers["Authorization"] = `Bearer ${tokenRef.current}`;
    }
    const resp = await fetch(path, { ...init, headers });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || `HTTP ${resp.status}`);
    }
    return data;
  }, []);

  const refreshDiscovery = useCallback(async () => {
    try {
      const data = await apiFetch("/api/targets/discover");
      setTargets(data.targets || []);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }, [apiFetch]);

  async function refreshRuns() {
    try {
      const data = await apiFetch(`/api/runs?config_path=${encodeURIComponent(configPath)}`);
      setRuns(data.runs || []);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  useEffect(() => {
    refreshDiscovery();
    refreshRuns();
  }, []);

  async function handlePlan() {
    try {
      const data = await apiFetch("/api/plan", {
        method: "POST",
        body: JSON.stringify({ config_path: configPath, profile: profile || null }),
      });
      setPlanResult(data);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  async function handleStartRun(resumeFailed = false) {
    try {
      setLiveEvents([]);
      const data = await apiFetch("/api/runs", {
        method: "POST",
        body: JSON.stringify({
          config_path: configPath,
          profile: profile || null,
          resume_failed: resumeFailed,
        }),
      });
      setActiveJobId(data.job_id);
      setTab("runs");
      const sseUrl = `/api/jobs/${data.job_id}/events?token=${encodeURIComponent(tokenRef.current)}`;
      const es = new EventSource(sseUrl);
      for (const evName of ["run.started", "variant.completed", "run.finished", "run.error"]) {
        es.addEventListener(evName, (ev: MessageEvent) => {
          const parsed = JSON.parse(ev.data);
          setLiveEvents((prev) => [...prev, parsed]);
          if (evName === "run.finished" || evName === "run.error") {
            es.close();
            setActiveJobId(null);
            refreshRuns();
            if (parsed.run_id) openRun(parsed.run_id);
          }
        });
      }
      es.addEventListener("done", () => {
        es.close();
        setActiveJobId(null);
      });
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  async function handleStop(runId: string) {
    if (!window.confirm(`Stop active run ${runId}?`)) {
      return;
    }
    try {
      await apiFetch(`/api/runs/${encodeURIComponent(runId)}/stop`, { method: "POST" });
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  async function openRun(runId: string) {
    try {
      const data = await apiFetch(
        `/api/runs/${encodeURIComponent(runId)}?config_path=${encodeURIComponent(configPath)}`
      );
      setSelectedRun(data);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  async function handleSaveBaseline(runId: string) {
    try {
      const res = await apiFetch("/api/baselines/save", {
        method: "POST",
        body: JSON.stringify({ config_path: configPath, run_id: runId, name: "main" }),
      });
      setBaselineSaved(res.baseline_path);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  return (
    <div className="min-h-screen bg-white text-neutral-900">
      <header className="bg-[#FF0000] text-white px-6 py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="font-semibold tracking-tight text-lg">ContextProof</span>
          <span className="text-xs uppercase tracking-widest opacity-80">Local Control Plane</span>
        </div>
        <nav className="flex items-center gap-4 text-sm">
          {(["targets", "preflight", "runs"] as Tab[]).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3 py-1 rounded ${
                tab === t ? "bg-white text-[#FF0000] font-semibold" : "text-white/90 hover:bg-white/15"
              }`}
            >
              {t === "targets" ? "Targets" : t === "preflight" ? "Plan & Run" : "Runs & Traces"}
            </button>
          ))}
        </nav>
      </header>

      <main className="max-w-6xl mx-auto p-6 space-y-6">
        {errorMsg && (
          <div className="border border-red-300 bg-red-50 text-red-900 px-4 py-3 rounded text-sm">
            {errorMsg}
          </div>
        )}

        <div className="flex flex-wrap items-end gap-4 bg-neutral-50 border border-neutral-200 p-4 rounded">
          <label className="flex-1 min-w-[240px] text-xs font-medium text-neutral-600">
            Config YAML
            <input
              value={configPath}
              onChange={(e) => setConfigPath(e.target.value)}
              className="mt-1 w-full bg-white border border-neutral-300 rounded px-3 py-1.5 text-sm font-mono"
            />
          </label>
          <label className="w-44 text-xs font-medium text-neutral-600">
            Profile
            <input
              value={profile}
              onChange={(e) => setProfile(e.target.value)}
              className="mt-1 w-full bg-white border border-neutral-300 rounded px-3 py-1.5 text-sm font-mono"
            />
          </label>
        </div>

        {tab === "targets" && (
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Read-Only Local Target Discovery</h2>
              <div className="flex gap-2">
                <button
                  onClick={refreshDiscovery}
                  className="px-3 py-1.5 bg-neutral-900 text-white text-xs rounded"
                >
                  Re-probe Loopback
                </button>
                <button
                  onClick={async () => {
                    const res = await apiFetch("/api/targets/hermes/preview");
                    setHermesPreview(res.env_snippet);
                  }}
                  className="px-3 py-1.5 border border-neutral-300 text-xs rounded"
                >
                  Hermes Setup Preview
                </button>
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {targets.length === 0 ? (
                <div className="border border-dashed border-neutral-300 p-6 rounded text-sm text-neutral-500">
                  No local Ollama (11434) or Hermes (8642) gateways detected. Use custom endpoint URLs in YAML.
                </div>
              ) : (
                targets.map((t, i) => (
                  <div key={i} className="border border-neutral-200 p-4 rounded space-y-2">
                    <div className="flex justify-between text-sm font-medium">
                      <span>{t.kind}</span>
                      <span className="font-mono text-xs px-2 py-0.5 bg-neutral-100 rounded">{t.status}</span>
                    </div>
                    <div className="font-mono text-xs text-neutral-600">{t.url}</div>
                    {t.notes.map((n, j) => (
                      <p key={j} className="text-xs text-neutral-600">{n}</p>
                    ))}
                  </div>
                ))
              )}
            </div>
            {hermesPreview && (
              <pre className="bg-neutral-900 text-neutral-100 p-4 rounded text-xs overflow-x-auto">
                {hermesPreview}
              </pre>
            )}
            <div className="border border-neutral-200 p-4 rounded space-y-3">
              <div className="text-sm font-medium">OS Keyring Credential Storage</div>
              <div className="flex flex-wrap items-end gap-3">
                <label className="text-xs font-medium text-neutral-600 flex-1 min-w-[180px]">
                  Account / Env Key
                  <input
                    value={credAccount}
                    onChange={(e) => setCredAccount(e.target.value)}
                    className="mt-1 w-full bg-white border border-neutral-300 rounded px-3 py-1.5 text-sm font-mono"
                  />
                </label>
                <label className="text-xs font-medium text-neutral-600 flex-1 min-w-[200px]">
                  Secret Value
                  <div className="mt-1 flex items-center gap-1.5">
                    <input
                      type={showSecret ? "text" : "password"}
                      value={credSecret}
                      onChange={(e) => setCredSecret(e.target.value)}
                      placeholder="sk-..."
                      className="w-full bg-white border border-neutral-300 rounded px-3 py-1.5 text-sm font-mono"
                    />
                    <button
                      type="button"
                      onClick={() => setShowSecret((v) => !v)}
                      aria-label={showSecret ? "Hide secret value" : "Show secret value"}
                      className="px-2.5 py-1.5 border border-neutral-300 bg-neutral-50 hover:bg-neutral-100 rounded text-xs font-medium text-neutral-700 shrink-0"
                    >
                      {showSecret ? "Hide" : "Show"}
                    </button>
                  </div>
                </label>
                <button
                  onClick={async () => {
                    try {
                      const res = await apiFetch("/api/credentials", {
                        method: "POST",
                        body: JSON.stringify({
                          service_name: "contextproof",
                          account: credAccount,
                          secret: credSecret,
                        }),
                      });
                      setCredSecret("");
                      setCredStatus(
                        res.stored_in_keyring
                          ? `Saved ${res.account} in OS keyring.`
                          : `Keyring unavailable; export ${res.account} in environment.`
                      );
                    } catch (e: any) {
                      setErrorMsg(e.message);
                    }
                  }}
                  disabled={!credAccount.trim() || !credSecret.trim()}
                  className="px-3 py-1.5 bg-neutral-900 disabled:opacity-40 text-white text-xs rounded"
                >
                  Save to Keyring
                </button>
              </div>
              {credStatus && <div className="text-xs text-neutral-600">{credStatus}</div>}
            </div>
          </section>
        )}

        {tab === "preflight" && (
          <section className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <button onClick={handlePlan} className="px-4 py-2 bg-neutral-900 text-white text-sm rounded">
                Generate Preflight Plan (0 spend)
              </button>
              <button onClick={() => handleStartRun(false)} className="px-4 py-2 bg-[#FF0000] text-white text-sm rounded">
                Run Evaluation
              </button>
              <button onClick={() => handleStartRun(true)} className="px-4 py-2 border border-neutral-300 text-sm rounded">
                Resume Failed
              </button>
            </div>

            {planResult && (
              <div className="border border-neutral-200 rounded p-4 space-y-3">
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                  <div><div className="text-xs text-neutral-500">Execution Mode</div><div className="font-mono">{planResult.execution_mode}</div></div>
                  <div><div className="text-xs text-neutral-500">Requests</div><div className="font-mono">{planResult.plan.total_requests}</div></div>
                  <div><div className="text-xs text-neutral-500">Effective Tokens</div><div className="font-mono">{planResult.plan.effective_estimated_input_tokens}</div></div>
                  <div><div className="text-xs text-neutral-500">Min Remaining</div><div className="font-mono">{planResult.plan.min_remaining_capacity_tokens}</div></div>
                </div>
                <div className="bg-neutral-900 text-neutral-100 p-3 rounded font-mono text-xs">
                  CLI Equivalent: {planResult.cli_command}
                </div>
              </div>
            )}
          </section>
        )}

        {tab === "runs" && (
          <section className="space-y-4">
            {activeJobId && (
              <div className="border border-amber-300 bg-amber-50 p-4 rounded text-xs space-y-2">
                <div className="font-semibold">Live Job: {activeJobId} ({liveEvents.length} events)</div>
              </div>
            )}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="border border-neutral-200 rounded p-3 space-y-2">
                <div className="flex justify-between items-center">
                  <h3 className="text-sm font-semibold">Persisted Runs</h3>
                  <button onClick={refreshRuns} className="text-xs underline">Refresh</button>
                </div>
                <div className="space-y-1.5 max-h-[420px] overflow-y-auto">
                  {runs.map((r) => (
                    <button
                      key={r.run_id}
                      onClick={() => openRun(r.run_id)}
                      className="w-full text-left p-2 rounded border border-neutral-200 hover:bg-neutral-50 text-xs"
                    >
                      <div className="font-mono font-medium truncate">{r.run_id}</div>
                      <div className="text-neutral-500">{r.status} · {r.model_id}</div>
                    </button>
                  ))}
                </div>
              </div>

              <div className="md:col-span-2 border border-neutral-200 rounded p-4 space-y-4">
                {!selectedRun ? (
                  <p className="text-sm text-neutral-500">Select a run to inspect verdicts, metrics, and traces.</p>
                ) : (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="font-mono text-sm font-semibold">{selectedRun.manifest.run_id}</div>
                        <div className="text-xs text-neutral-500">
                          Verdict: {selectedRun.verdict?.status || selectedRun.manifest.status} · Mode: {selectedRun.manifest.execution_mode}
                        </div>
                      </div>
                      <div className="flex gap-2">
                        {selectedRun.manifest.status === "running" && (
                          <button
                            onClick={() => handleStop(selectedRun.manifest.run_id)}
                            className="px-3 py-1 bg-neutral-900 text-white text-xs rounded"
                          >
                            Stop
                          </button>
                        )}
                        <button
                          onClick={() => handleSaveBaseline(selectedRun.manifest.run_id)}
                          className="px-3 py-1 bg-[#FF0000] text-white text-xs rounded"
                        >
                          Save Baseline (main)
                        </button>
                      </div>
                    </div>
                    {baselineSaved && <div className="text-xs text-emerald-700 font-mono">Saved: {baselineSaved}</div>}
                    <div className="space-y-2 max-h-[380px] overflow-y-auto">
                      {(selectedRun.results || []).map((vr: any) => (
                        <div key={vr.variant_key} className="border border-neutral-200 p-2.5 rounded text-xs">
                          <div className="flex justify-between font-mono">
                            <span>{vr.variant_key}</span>
                            <span>{vr.execution_error ? "ERROR" : vr.answer_grade?.passed ? "PASS" : "FAIL"}</span>
                          </div>
                          {vr.agent_trace && vr.agent_trace.tool_calls?.length > 0 && (
                            <div className="mt-1 text-neutral-600 font-mono">
                              Tools ({vr.agent_trace.trace_completeness}):{" "}
                              {vr.agent_trace.tool_calls.map((tc: any) => tc.tool_name).join(" -> ")}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
