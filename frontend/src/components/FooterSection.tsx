import {
  GITHUB_URL,
  LAST_UPDATED,
  RELEASE_PAGE_URL,
  RELEASE_TAG,
} from "../data/showcaseContent";
import { formatUtmTag, type UtmParams } from "../utils/utm";

export function FooterSection({ utm = {} }: { utm?: UtmParams }) {
  const utmLabel = formatUtmTag(utm);

  return (
    <footer className="w-full bg-[#FF0000] border-t border-white/25 text-white py-12">
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div>
          <p className="font-serif italic text-2xl text-white">
            context<span className="text-black font-semibold">.</span>proof
          </p>
          <p className="text-[13px] text-white/85 mt-1">
            MIT License · Updated {LAST_UPDATED} · Open-source long-context LLM evaluation &amp; CI
            regression gate.
          </p>
          {utmLabel && (
            <p className="text-[11px] font-mono text-white/75 mt-1">
              Session source: {utmLabel}
            </p>
          )}
        </div>

        <div className="no-print flex flex-wrap items-center gap-3 text-[13px]">
          <a
            href="#faq"
            className="bg-black/25 hover:bg-black/40 border border-white/25 text-white px-4 py-2 rounded-full transition-colors"
          >
            More Info
          </a>
          <a
            href="/api/docs"
            target="_blank"
            rel="noreferrer"
            className="bg-black/25 hover:bg-black/40 border border-white/25 text-white px-4 py-2 rounded-full transition-colors"
          >
            API &amp; CORS Docs
          </a>
          <a
            href={RELEASE_PAGE_URL}
            target="_blank"
            rel="noreferrer"
            className="bg-black/25 hover:bg-black/40 border border-white/25 text-white px-4 py-2 rounded-full transition-colors"
          >
            Releases ({RELEASE_TAG})
          </a>
          <a
            href={`${GITHUB_URL}/blob/main/docs/QUICKSTART.md`}
            target="_blank"
            rel="noreferrer"
            className="bg-black/25 hover:bg-black/40 border border-white/25 text-white px-4 py-2 rounded-full transition-colors"
          >
            Quickstart Docs
          </a>
          <a
            href={`${GITHUB_URL}/blob/main/docs/CONFIGURATION.md`}
            target="_blank"
            rel="noreferrer"
            className="bg-black/25 hover:bg-black/40 border border-white/25 text-white px-4 py-2 rounded-full transition-colors"
          >
            Config Reference
          </a>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="bg-white hover:bg-white/90 text-[#FF0000] font-semibold px-4 py-2 rounded-full transition-colors"
          >
            GitHub · Aadrit555/ContextProof ↗
          </a>
        </div>
      </div>
    </footer>
  );
}
