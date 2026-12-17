export interface UtmParams {
  source?: string;
  medium?: string;
  campaign?: string;
}

const STORAGE_KEY = "cp_utm_session";

export function captureUtmParams(): UtmParams {
  if (typeof window === "undefined") return {};
  const qs = new URLSearchParams(window.location.search);
  const next: UtmParams = {};
  const s = qs.get("utm_source");
  const m = qs.get("utm_medium");
  const c = qs.get("utm_campaign");
  if (s) next.source = s.slice(0, 64);
  if (m) next.medium = m.slice(0, 64);
  if (c) next.campaign = c.slice(0, 64);

  if (Object.keys(next).length > 0) {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // sessionStorage optional
    }
    return next;
  }

  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as UtmParams) : {};
  } catch {
    return {};
  }
}

export function formatUtmTag(utm: UtmParams): string | null {
  const parts = [utm.source, utm.medium, utm.campaign].filter(Boolean);
  return parts.length > 0 ? parts.join(" / ") : null;
}
