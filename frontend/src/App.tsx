import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import { BaselinesWorkspace } from "./components/BaselinesWorkspace";
import { RunsWorkspace } from "./components/RunsWorkspace";
import { SettingsWorkspace } from "./components/SettingsWorkspace";
import { SuitesWorkspace } from "./components/SuitesWorkspace";
import { TargetsWorkspace } from "./components/TargetsWorkspace";
import { TechNoirOverview } from "./components/TechNoirOverview";
import { WorkspaceOverview } from "./components/WorkspaceOverview";
import type {
  BaselineItem,
  HealthResponse,
  NavSection,
  RunDetailResponse,
  RunSummaryItem,
  SourceDocItem,
  SuiteCaseItem,
} from "./types/api";

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>("overview");
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [runs, setRuns] = useState<RunSummaryItem[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<RunDetailResponse | null>(null);
  const [suitesData, setSuitesData] = useState<{
    suite_hash: string;
    corpus_hash: string;
    cases: SuiteCaseItem[];
    sources: SourceDocItem[];
  } | null>(null);
  const [baselinesData, setBaselinesData] = useState<{
    baselines_dir: string;
    configured_baseline_path: string | null;
    baselines: BaselineItem[];
  } | null>(null);
  const [targetsData, setTargetsData] = useState<{
    model: Record<string, unknown>;
    api_key_set: boolean;
    application: Record<string, unknown>;
    positional_profiles: Record<string, Record<string, unknown>>;
    warnings: string[];
  } | null>(null);
  const [settingsData, setSettingsData] = useState<{
    config_path: string;
    config_dir: string;
    resolved_output_dir: string;
    resolved_baselines_dir: string;
    config: Record<string, unknown>;
    warnings: string[];
  } | null>(null);

  const workspaceRef = useRef<HTMLDivElement | null>(null);

  const loadRunDetail = useCallback(async (runId: string) => {
    setSelectedRunId(runId);
    try {
      const detail = await api.getRun(runId);
      setSelectedDetail(detail);
    } catch {
      setSelectedDetail(null);
    }
  }, []);

  const refreshAll = useCallback(
    async (preferRunId?: string) => {
      try {
        const [h, r, s, b, t, cfg] = await Promise.all([
          api.health(),
          api.listRuns(),
          api.getSuites(),
          api.listBaselines(),
          api.getTargets(),
          api.getSettings(),
        ]);
        setHealth(h);
        setRuns(r.runs);
        setSuitesData(s);
        setBaselinesData(b);
        setTargetsData(t);
        setSettingsData(cfg);
        setApiOnline(true);
        setApiError(null);

        const targetId = preferRunId || r.runs[0]?.run_id;
        if (targetId) {
          await loadRunDetail(targetId);
        } else {
          setSelectedRunId(null);
          setSelectedDetail(null);
        }
      } catch (err) {
        setApiOnline(false);
        setApiError(err instanceof Error ? err.message : "Unable to reach ContextProof API");
      }
    },
    [loadRunDetail]
  );

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const handleSelectSection = (section: NavSection, runId?: string) => {
    setActiveSection(section);
    if (runId) {
      void loadRunDetail(runId);
    }
    if (section === "overview") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    } else {
      workspaceRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <div className="min-h-screen w-full bg-white text-neutral-900 font-manrope">
      <TechNoirOverview
        activeSection={activeSection}
        onSelectSection={(sec) => handleSelectSection(sec)}
        apiOnline={apiOnline}
      />

      {/* Functional Workspace Below the Cinematic Section */}
      <div
        ref={workspaceRef}
        id="workspace"
        className="w-full bg-white border-t border-neutral-200"
      >
        {/* Subtle secondary workspace bar */}
        <div className="max-w-7xl mx-auto px-6 sm:px-10 pt-8 pb-4 flex flex-wrap items-center justify-between gap-4 border-b border-neutral-100">
          <div className="flex flex-wrap gap-6 text-xs uppercase tracking-[0.2em]">
            {(
              ["overview", "runs", "suites", "baselines", "targets", "settings"] as NavSection[]
            ).map((sec) => (
              <button
                key={sec}
                type="button"
                onClick={() => setActiveSection(sec)}
                className={`pb-2 cursor-pointer transition-colors ${
                  activeSection === sec
                    ? "border-b-2 border-[#FF0000] text-neutral-900 font-semibold"
                    : "text-neutral-500 hover:text-neutral-900"
                }`}
              >
                {sec}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => void refreshAll(selectedRunId ?? undefined)}
            className="text-[11px] uppercase tracking-[0.2em] border border-neutral-300 px-3 py-1.5 hover:border-neutral-900 cursor-pointer"
          >
            Refresh Data
          </button>
        </div>

        <main className="max-w-7xl mx-auto px-6 sm:px-10 py-12">
          {apiOnline === false && (
            <div className="mb-8 border border-[#FF0000] bg-neutral-50 p-4 text-xs text-neutral-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <strong className="text-[#FF0000] uppercase tracking-wider mr-2">
                  Python API Offline
                </strong>
                Start the backend with{" "}
                <code className="bg-white border border-neutral-200 px-1.5 py-0.5">
                  contextproof serve --config examples/contextproof.yaml
                </code>
                {apiError ? ` (${apiError})` : ""}
              </div>
              <button
                type="button"
                onClick={() => void refreshAll()}
                className="bg-[#FF0000] text-white px-3 py-1 uppercase tracking-wider font-semibold cursor-pointer"
              >
                Retry
              </button>
            </div>
          )}

          {activeSection === "overview" && (
            <WorkspaceOverview
              health={health}
              runs={runs}
              baselines={baselinesData?.baselines ?? []}
              onNavigate={handleSelectSection}
            />
          )}

          {activeSection === "runs" && (
            <RunsWorkspace
              runs={runs}
              baselines={baselinesData?.baselines ?? []}
              selectedRunId={selectedRunId}
              selectedDetail={selectedDetail}
              onSelectRun={(id) => void loadRunDetail(id)}
              onRefresh={refreshAll}
            />
          )}

          {activeSection === "suites" && (
            <SuitesWorkspace
              suiteHash={suitesData?.suite_hash ?? ""}
              corpusHash={suitesData?.corpus_hash ?? ""}
              cases={suitesData?.cases ?? []}
              sources={suitesData?.sources ?? []}
            />
          )}

          {activeSection === "baselines" && (
            <BaselinesWorkspace
              baselinesDir={baselinesData?.baselines_dir ?? "baselines"}
              configuredPath={baselinesData?.configured_baseline_path ?? null}
              baselines={baselinesData?.baselines ?? []}
              runs={runs}
              onRefresh={() => refreshAll(selectedRunId ?? undefined)}
            />
          )}

          {activeSection === "targets" && <TargetsWorkspace targets={targetsData} />}

          {activeSection === "settings" && <SettingsWorkspace settings={settingsData} />}
        </main>
      </div>
    </div>
  );
}

export default App;
