import { useState } from "react";
import { motion } from "motion/react";
import { api } from "../api/client";

interface TargetsWorkspaceProps {
  targets: {
    model: Record<string, unknown>;
    api_key_set: boolean;
    application: Record<string, unknown>;
    positional_profiles: Record<string, Record<string, unknown>>;
    warnings: string[];
  } | null;
}

export function TargetsWorkspace({ targets }: TargetsWorkspaceProps) {
  const [busy, setBusy] = useState(false);
  const [validationRes, setValidationRes] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const runValidate = async (probe: boolean) => {
    setBusy(true);
    setErr(null);
    try {
      const res = await api.validateTargets(probe);
      setValidationRes(JSON.stringify(res, null, 2));
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-8"
    >
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-200 pb-6">
        <div>
          <p className="text-[11px] uppercase tracking-[0.25em] text-[#FF0000] font-semibold mb-2">
            Inference &amp; Application Endpoints
          </p>
          <h1 className="font-italiana text-4xl sm:text-5xl text-neutral-900">
            Targets &amp; Validation
          </h1>
        </div>
        <div className="flex gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={() => runValidate(false)}
            className="border border-neutral-900 px-4 py-2 text-xs uppercase tracking-[0.18em] hover:bg-neutral-900 hover:text-white cursor-pointer"
          >
            Validate Config
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => runValidate(true)}
            className="bg-[#FF0000] text-white px-4 py-2 text-xs uppercase tracking-[0.18em] font-semibold hover:bg-neutral-900 cursor-pointer"
          >
            Probe Endpoint
          </button>
        </div>
      </div>

      {targets ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="border border-neutral-200 bg-neutral-50 p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-italiana text-2xl text-neutral-900">
                Reader Model Target
              </h2>
              <span className="text-xs font-mono">
                API Key Env: {targets.api_key_set ? "SET" : "UNSET"}
              </span>
            </div>
            <pre className="text-xs bg-white border border-neutral-200 p-4 overflow-x-auto">
              {JSON.stringify(targets.model, null, 2)}
            </pre>
          </div>

          <div className="border border-neutral-200 bg-neutral-50 p-5 space-y-3">
            <h2 className="font-italiana text-2xl text-neutral-900">
              HTTP Application Target
            </h2>
            <pre className="text-xs bg-white border border-neutral-200 p-4 overflow-x-auto">
              {JSON.stringify(targets.application, null, 2)}
            </pre>
          </div>
        </div>
      ) : (
        <p className="text-sm text-neutral-500">Target configuration unavailable.</p>
      )}

      {err && (
        <div className="border border-[#FF0000] bg-white p-3 text-xs text-[#FF0000]">{err}</div>
      )}
      {validationRes && (
        <div className="border border-neutral-200 bg-white p-4">
          <div className="text-[11px] uppercase tracking-[0.2em] text-neutral-500 mb-2">
            Doctor / Validation Output
          </div>
          <pre className="text-xs overflow-x-auto">{validationRes}</pre>
        </div>
      )}
    </motion.div>
  );
}
