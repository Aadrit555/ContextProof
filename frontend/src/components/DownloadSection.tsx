import { useEffect, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  DOWNLOAD_ARTIFACTS,
  GITHUB_URL,
  RELEASE_PAGE_URL,
  RELEASE_TAG,
  RELEASE_VERSION,
} from "../data/showcaseContent";

interface TransferState {
  status: "downloading" | "verifying" | "done" | "rate_limited" | "error";
  loadedBytes: number;
  totalBytes: number | null;
  message: string;
}

interface RateLimitState {
  limit: number;
  remaining: number;
  resetEpoch: number;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DownloadSection() {
  const reduced = useReducedMotion();
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [transfers, setTransfers] = useState<Record<string, TransferState>>({});
  const [rateLimit, setRateLimit] = useState<RateLimitState | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/rate-limit")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!active || !data || typeof data.limit !== "number") return;
        setRateLimit({
          limit: data.limit,
          remaining: data.remaining,
          resetEpoch: data.reset_epoch,
        });
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  const syncRateHeaders = (headers: Headers) => {
    const lim = Number(headers.get("X-RateLimit-Limit"));
    const rem = Number(headers.get("X-RateLimit-Remaining"));
    const rst = Number(headers.get("X-RateLimit-Reset"));
    if (!Number.isNaN(lim) && !Number.isNaN(rem)) {
      setRateLimit({ limit: lim, remaining: rem, resetEpoch: Number.isNaN(rst) ? 0 : rst });
    }
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1800);
    } catch {
      setCopiedId(null);
    }
  };

  const handleStreamDownload = async (
    item: (typeof DOWNLOAD_ARTIFACTS)[number],
    attempt = 1
  ): Promise<void> => {
    setTransfers((prev) => ({
      ...prev,
      [item.id]: {
        status: "downloading",
        loadedBytes: 0,
        totalBytes: item.sizeBytes,
        message: attempt > 1 ? `Retrying stream (attempt ${attempt}/2)...` : "Connecting to edge stream...",
      },
    }));

    try {
      const resp = await fetch(item.href);
      syncRateHeaders(resp.headers);

      if (resp.status === 429) {
        const retrySec = Number(resp.headers.get("Retry-After") || "5");
        setTransfers((prev) => ({
          ...prev,
          [item.id]: {
            status: "rate_limited",
            loadedBytes: 0,
            totalBytes: item.sizeBytes,
            message: `Burst limit reached (429). Retry after ${retrySec}s or use GitHub mirror.`,
          },
        }));
        return;
      }

      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`);
      }

      const lenHdr = resp.headers.get("Content-Length");
      const totalBytes = lenHdr ? Number(lenHdr) : item.sizeBytes;
      const reader = resp.body?.getReader();

      let blob: Blob;
      if (!reader) {
        blob = await resp.blob();
      } else {
        const chunks: BlobPart[] = [];
        let loaded = 0;
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (value) {
            chunks.push(new Uint8Array(value));
            loaded += value.byteLength;
            setTransfers((prev) => ({
              ...prev,
              [item.id]: {
                status: "downloading",
                loadedBytes: loaded,
                totalBytes,
                message: `Streaming ${formatBytes(loaded)}${totalBytes ? ` / ${formatBytes(totalBytes)}` : ""}`,
              },
            }));
          }
        }
        blob = new Blob(chunks, {
          type: resp.headers.get("Content-Type") || "application/octet-stream",
        });
      }

      const objectUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objectUrl;
      a.download = item.filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(objectUrl), 10000);

      setTransfers((prev) => ({
        ...prev,
        [item.id]: {
          status: "done",
          loadedBytes: blob.size,
          totalBytes: blob.size,
          message: `Downloaded ${formatBytes(blob.size)}`,
        },
      }));
    } catch (err) {
      if (attempt < 2) {
        await new Promise((r) => setTimeout(r, 800));
        return handleStreamDownload(item, attempt + 1);
      }
      setTransfers((prev) => ({
        ...prev,
        [item.id]: {
          status: "error",
          loadedBytes: 0,
          totalBytes: item.sizeBytes,
          message: `Stream error (${err instanceof Error ? err.message : "network"}). Use direct link or mirror.`,
        },
      }));
    }
  };

  return (
    <section
      id="download"
      className="relative w-full bg-[#FF0000] text-white pt-20 md:pt-28 pb-6 border-t border-white/20"
    >
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 pb-16 md:pb-20">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 md:gap-10 pb-10 md:pb-14">
          <div className="md:col-span-8">
            <p className="text-[11px] uppercase tracking-[0.22em] text-white/85 font-medium mb-3">
              Release {RELEASE_TAG} · Python 3.11+ · MIT License
            </p>
            <h2 className="font-serif italic text-[40px] sm:text-[52px] md:text-[64px] tracking-[-0.02em] leading-[1.02] text-white">
              Download{" "}
              <span className="text-black">ContextProof.</span>
            </h2>
          </div>

          <div className="md:col-span-4 flex flex-col justify-end gap-3">
            <p className="text-white/90 text-[15px] leading-relaxed max-w-[400px]">
              Same-origin edge downloads at <code className="text-white font-mono">/downloads/*</code>{" "}
              with transparent SHA-256 verification and rate-limit headers, backed by v{RELEASE_VERSION} GitHub Releases.
            </p>
            <div className="flex flex-wrap items-center gap-4 text-[13px]">
              <a
                href={RELEASE_PAGE_URL}
                target="_blank"
                rel="noreferrer"
                className="text-white font-medium underline underline-offset-4 decoration-white"
              >
                GitHub Release {RELEASE_TAG} ↗
              </a>
              <a
                href="/api/release"
                target="_blank"
                rel="noreferrer"
                className="text-white/90 hover:text-white font-mono text-[12px] underline underline-offset-4 decoration-white/50"
              >
                /api/release
              </a>
              <a
                href="/api/rate-limit"
                target="_blank"
                rel="noreferrer"
                className="text-white/90 hover:text-white font-mono text-[12px] underline underline-offset-4 decoration-white/50"
              >
                /api/rate-limit
              </a>
              <a
                href="/api/docs"
                target="_blank"
                rel="noreferrer"
                className="text-white/90 hover:text-white font-mono text-[12px] underline underline-offset-4 decoration-white/50"
              >
                /api/docs
              </a>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 md:gap-6">
          {DOWNLOAD_ARTIFACTS.map((item, idx) => {
            const tx = transfers[item.id];
            const pct =
              tx && tx.totalBytes && tx.totalBytes > 0
                ? Math.min(100, Math.round((tx.loadedBytes / tx.totalBytes) * 100))
                : tx?.status === "done"
                  ? 100
                  : 0;

            return (
              <motion.div
                key={item.id}
                initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.55, delay: idx * 0.06 }}
                className="flex flex-col justify-between bg-black/20 rounded-2xl p-6 ring-1 ring-white/25 hover:ring-white/45 transition-colors gap-5"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-block text-[10px] uppercase tracking-[0.2em] text-white/90 font-semibold">
                      {item.badge}
                    </span>
                    <a
                      href={item.mirrorHref}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[11px] text-white/75 hover:text-white transition-colors"
                    >
                      GitHub Mirror ↗
                    </a>
                  </div>
                  <h3 className="text-white text-[20px] font-semibold tracking-[-0.01em]">
                    {item.title}
                  </h3>
                  <p className="text-white/85 text-[13px] leading-relaxed">{item.description}</p>

                  {item.sha256 && (
                    <div className="text-[11px] font-mono text-white/75 break-all">
                      SHA-256: <span className="text-white">{item.sha256}</span>
                    </div>
                  )}

                  <div className="bg-black/35 rounded-xl ring-1 ring-white/15 px-3.5 py-2.5 text-[11px] font-mono text-white break-all">
                    {item.command}
                  </div>

                  {tx && (
                    <div className="space-y-1.5 pt-1">
                      <div className="h-1.5 w-full bg-black/30 rounded-full overflow-hidden">
                        <div
                          className={`h-full transition-all duration-150 ${
                            tx.status === "error" || tx.status === "rate_limited"
                              ? "bg-amber-300"
                              : "bg-white"
                          }`}
                          style={{ width: `${pct || 100}%` }}
                        />
                      </div>
                      <p className="text-[11px] font-mono text-white/90">{tx.message}</p>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2.5 pt-1">
                  <a
                    href={item.href}
                    download={item.filename}
                    className="inline-flex items-center gap-1.5 bg-white hover:bg-white/90 text-[#FF0000] text-[13px] font-semibold px-4 py-2 rounded-full transition-colors"
                  >
                    <span>{item.buttonLabel} ↓</span>
                  </a>

                  <button
                    type="button"
                    onClick={() => void handleStreamDownload(item)}
                    className="inline-flex items-center gap-1.5 bg-black/25 hover:bg-black/40 border border-white/25 text-white text-[12px] font-medium px-3.5 py-2 rounded-full transition-colors cursor-pointer"
                  >
                    <span>{tx?.status === "error" ? "Retry Stream" : "Stream + Progress"}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleCopy(item.id, item.command)}
                    className="inline-flex items-center gap-1.5 bg-black/25 hover:bg-black/40 border border-white/25 text-white text-[12px] font-medium px-3.5 py-2 rounded-full transition-colors cursor-pointer"
                  >
                    <span>{copiedId === item.id ? "Copied ✓" : "Copy pip"}</span>
                  </button>
                </div>
              </motion.div>
            );
          })}
        </div>

        <div className="mt-6 grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 bg-black/20 rounded-2xl ring-1 ring-white/25 px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[13px] text-white/90">
            <div>
              <span className="text-white font-semibold mr-2">Run Local Web UI after install:</span>
              <code className="text-white font-mono">contextproof ui</code> opens the loopback
              FastAPI + React workspace without sending keys or payloads externally.
            </div>
            <a
              href={`${GITHUB_URL}/releases`}
              target="_blank"
              rel="noreferrer"
              className="text-[12px] uppercase tracking-[0.18em] text-white hover:underline font-semibold shrink-0 transition-colors"
            >
              All Releases ↗
            </a>
          </div>

          <div className="lg:col-span-4 bg-black/20 rounded-2xl ring-1 ring-white/25 px-6 py-4 flex items-center justify-between gap-3 text-[12px] font-mono text-white/90">
            <div>
              <div className="text-white font-sans font-semibold text-[13px]">Download Burst Policy</div>
              <div>
                {rateLimit
                  ? `${rateLimit.remaining}/${rateLimit.limit} req/min remaining`
                  : "60 req/min token bucket · Retry-After on 429"}
              </div>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-white text-[#FF0000] font-semibold text-[11px] shrink-0">
              X-RateLimit-*
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
