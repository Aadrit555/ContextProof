import { useState } from "react";

const NOTICE_KEY = "cp_notice_ack";

export function CookieBanner() {
  const [dismissed, setDismissed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(NOTICE_KEY) === "1";
    } catch {
      return false;
    }
  });

  if (dismissed) return null;

  const accept = () => {
    try {
      localStorage.setItem(NOTICE_KEY, "1");
    } catch {
      // storage optional
    }
    setDismissed(true);
  };

  return (
    <aside
      aria-label="Privacy and edge caching notice"
      className="no-print fixed bottom-5 left-5 z-40 max-w-sm bg-black/75 backdrop-blur-md text-white border border-white/25 rounded-2xl px-4 py-3 shadow-xl flex items-center justify-between gap-3 text-xs"
    >
      <p className="text-white/85 leading-snug">
        Static edge delivery via Cloudflare; theme &amp; notice state stay strictly in local browser
        storage.
      </p>
      <button
        type="button"
        onClick={accept}
        className="shrink-0 px-3 py-1.5 rounded-full bg-white text-[#FF0000] font-semibold hover:bg-white/90 transition-colors cursor-pointer"
      >
        OK
      </button>
    </aside>
  );
}
