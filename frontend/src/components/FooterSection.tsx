import { GITHUB_URL, RELEASE_PAGE_URL, RELEASE_TAG } from "../data/showcaseContent";

export function FooterSection() {
  return (
    <footer className="w-full bg-[#0C0C0C] border-t border-white/8 text-[#F5F5F5] py-12">
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div>
          <p className="font-serif italic text-2xl text-white">
            context<span className="text-[#FF0000]">.</span>proof
          </p>
          <p className="text-[13px] text-white/50 mt-1">
            MIT License · Open-source long-context LLM evaluation &amp; CI regression gate.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-[13px]">
          <a
            href="/api/docs"
            target="_blank"
            rel="noreferrer"
            className="bg-white/8 hover:bg-white/15 text-white px-4 py-2 rounded-full transition-colors"
          >
            API &amp; CORS Docs
          </a>
          <a
            href={RELEASE_PAGE_URL}
            target="_blank"
            rel="noreferrer"
            className="bg-white/8 hover:bg-white/15 text-white px-4 py-2 rounded-full transition-colors"
          >
            Releases ({RELEASE_TAG})
          </a>
          <a
            href={`${GITHUB_URL}/blob/main/docs/QUICKSTART.md`}
            target="_blank"
            rel="noreferrer"
            className="bg-white/8 hover:bg-white/15 text-white px-4 py-2 rounded-full transition-colors"
          >
            Quickstart Docs
          </a>
          <a
            href={`${GITHUB_URL}/blob/main/docs/CONFIGURATION.md`}
            target="_blank"
            rel="noreferrer"
            className="bg-white/8 hover:bg-white/15 text-white px-4 py-2 rounded-full transition-colors"
          >
            Config Reference
          </a>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="bg-[#FF0000] hover:bg-[#ff2626] text-white font-medium px-4 py-2 rounded-full transition-colors"
          >
            GitHub · Aadrit555/ContextProof ↗
          </a>
        </div>
      </div>
    </footer>
  );
}
