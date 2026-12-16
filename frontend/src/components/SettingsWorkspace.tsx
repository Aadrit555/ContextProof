import { motion } from "motion/react";

interface SettingsWorkspaceProps {
  settings: {
    config_path: string;
    config_dir: string;
    resolved_output_dir: string;
    resolved_baselines_dir: string;
    config: Record<string, unknown>;
    warnings: string[];
  } | null;
}

export function SettingsWorkspace({ settings }: SettingsWorkspaceProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-8"
    >
      <div className="border-b border-neutral-200 pb-6">
        <p className="text-[11px] uppercase tracking-[0.25em] text-[#FF0000] font-semibold mb-2">
          Local Project Configuration
        </p>
        <h1 className="font-italiana text-4xl sm:text-5xl text-neutral-900">
          Settings &amp; Resolved Paths
        </h1>
      </div>

      {settings ? (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="border border-neutral-200 bg-neutral-50 p-4">
              <div className="uppercase tracking-wider text-neutral-500 mb-1">
                Config YAML Path
              </div>
              <div className="font-mono break-all">{settings.config_path}</div>
            </div>
            <div className="border border-neutral-200 bg-neutral-50 p-4">
              <div className="uppercase tracking-wider text-neutral-500 mb-1">
                Config Directory (Relative Base)
              </div>
              <div className="font-mono break-all">{settings.config_dir}</div>
            </div>
            <div className="border border-neutral-200 bg-neutral-50 p-4">
              <div className="uppercase tracking-wider text-neutral-500 mb-1">
                Resolved Artifacts Directory
              </div>
              <div className="font-mono break-all">{settings.resolved_output_dir}</div>
            </div>
            <div className="border border-neutral-200 bg-neutral-50 p-4">
              <div className="uppercase tracking-wider text-neutral-500 mb-1">
                Resolved Baselines Directory
              </div>
              <div className="font-mono break-all">{settings.resolved_baselines_dir}</div>
            </div>
          </div>

          {settings.warnings.length > 0 && (
            <div className="border border-neutral-300 bg-neutral-50 p-4 text-xs">
              <div className="uppercase tracking-wider font-semibold text-neutral-700 mb-1">
                Configuration Warnings
              </div>
              <ul className="list-disc pl-5 text-neutral-600">
                {settings.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="border border-neutral-200 bg-white p-5">
            <div className="text-[11px] uppercase tracking-[0.2em] text-neutral-500 mb-3">
              Active Configuration (Secrets Unresolved / Redacted)
            </div>
            <pre className="text-xs bg-neutral-50 border border-neutral-200 p-4 overflow-x-auto">
              {JSON.stringify(settings.config, null, 2)}
            </pre>
          </div>
        </>
      ) : (
        <p className="text-sm text-neutral-500">Settings unavailable.</p>
      )}
    </motion.div>
  );
}
