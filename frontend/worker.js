const RELEASE_VERSION = "0.2.0";
const RELEASE_TAG = "v0.2.0";
const GITHUB_BASE = "https://github.com/Aadrit555/ContextProof";

const ARTIFACTS = {
  "contextproof-0.2.0-py3-none-any.whl": {
    upstream: `${GITHUB_BASE}/releases/download/${RELEASE_TAG}/contextproof-0.2.0-py3-none-any.whl`,
    contentType: "application/octet-stream",
    size: 179610,
    sha256: "2e0856775d031384f8ebd12cdd82a4bc5fa35deea89b0b0fd066d38cc09bbe09",
  },
  "contextproof-0.2.0.tar.gz": {
    upstream: `${GITHUB_BASE}/releases/download/${RELEASE_TAG}/contextproof-0.2.0.tar.gz`,
    contentType: "application/gzip",
    size: 2815953,
    sha256: "66df3ab0c57df310580acaf50a102a81c5eaab78d8773ad38df75cf4d802785c",
  },
  "ContextProof-main.zip": {
    upstream: `${GITHUB_BASE}/archive/refs/heads/main.zip`,
    contentType: "application/zip",
    size: null,
    sha256: null,
  },
};

const BUCKET_CAPACITY = 60;
const REFILL_PER_SEC = 1; // 60 requests/min sustained with full 60-request burst allowance
const buckets = new Map();

function getClientKey(request) {
  return request.headers.get("CF-Connecting-IP") || "global";
}

function inspectBucket(clientKey, nowMs) {
  const existing = buckets.get(clientKey);
  if (!existing) {
    return {
      tokens: BUCKET_CAPACITY,
      remaining: BUCKET_CAPACITY,
      resetEpoch: Math.ceil(nowMs / 1000) + 60,
      retryAfter: 0,
    };
  }
  const elapsedSec = Math.max(0, (nowMs - existing.updatedAt) / 1000);
  const replenished = Math.min(BUCKET_CAPACITY, existing.tokens + elapsedSec * REFILL_PER_SEC);
  const missingTokens = Math.max(0, BUCKET_CAPACITY - replenished);
  const resetSec = Math.ceil(missingTokens / REFILL_PER_SEC);
  return {
    tokens: replenished,
    remaining: Math.floor(replenished),
    resetEpoch: Math.ceil(nowMs / 1000) + resetSec,
    retryAfter: replenished < 1 ? Math.max(1, Math.ceil((1 - replenished) / REFILL_PER_SEC)) : 0,
  };
}

function consumeBucket(clientKey, nowMs) {
  const state = inspectBucket(clientKey, nowMs);
  if (state.tokens < 1) {
    return { allowed: false, ...state, remaining: 0 };
  }
  const nextTokens = state.tokens - 1;
  buckets.set(clientKey, { tokens: nextTokens, updatedAt: nowMs });
  if (buckets.size > 2000) {
    const oldestKey = buckets.keys().next().value;
    if (oldestKey) buckets.delete(oldestKey);
  }
  const missing = BUCKET_CAPACITY - nextTokens;
  const resetSec = Math.ceil(missing / REFILL_PER_SEC);
  return {
    allowed: true,
    remaining: Math.floor(nextTokens),
    resetEpoch: Math.ceil(nowMs / 1000) + resetSec,
    retryAfter: 0,
  };
}

function applyRateLimitHeaders(headers, rl) {
  headers.set("X-RateLimit-Limit", String(BUCKET_CAPACITY));
  headers.set("X-RateLimit-Remaining", String(Math.max(0, rl.remaining)));
  headers.set("X-RateLimit-Reset", String(rl.resetEpoch));
  headers.set("RateLimit-Limit", String(BUCKET_CAPACITY));
  headers.set("RateLimit-Remaining", String(Math.max(0, rl.remaining)));
  headers.set("RateLimit-Policy", `${BUCKET_CAPACITY};w=60`);
  if (!rl.allowed && rl.retryAfter > 0) {
    headers.set("Retry-After", String(rl.retryAfter));
  }
}

function jsonResponse(data, status, rl) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Expose-Headers":
      "X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset, RateLimit-Limit, RateLimit-Remaining, Retry-After",
  });
  applyRateLimitHeaders(headers, rl);
  return new Response(JSON.stringify(data, null, 2), { status, headers });
}

function buildDocsSpec(origin) {
  return {
    service: "ContextProof Edge Distribution & Metadata API",
    version: RELEASE_VERSION,
    release_tag: RELEASE_TAG,
    base_url: origin,
    cors: {
      allow_origin: "*",
      allow_methods: ["GET", "HEAD", "OPTIONS"],
      expose_headers: [
        "Content-Length",
        "Content-Disposition",
        "X-Checksum-SHA256",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
        "RateLimit-Limit",
        "RateLimit-Remaining",
        "Retry-After",
      ],
    },
    rate_limit: {
      strategy: "token-bucket",
      limit: BUCKET_CAPACITY,
      window_seconds: 60,
      refill_rate_per_second: REFILL_PER_SEC,
      exceeded_status: 429,
      retry_header: "Retry-After",
    },
    endpoints: [
      { method: "GET", path: "/api/docs", description: "HTML or JSON API & CORS documentation" },
      { method: "GET", path: "/api/release", description: "Release v0.2.0 artifact & SHA-256 manifest" },
      { method: "GET", path: "/api/rate-limit", description: "Current IP token-bucket quota status" },
      {
        method: "GET/HEAD",
        path: "/downloads/{filename}",
        description: "Direct binary download with Content-Disposition: attachment",
        files: Object.keys(ARTIFACTS),
      },
    ],
  };
}

function buildDocsHtml(origin) {
  const rows = Object.entries(ARTIFACTS)
    .map(
      ([fn, meta]) =>
        `<tr><td><code>/downloads/${fn}</code></td><td>${meta.size ?? "latest"}</td><td><code>${meta.sha256 ?? "dynamic archive"}</code></td><td><a href="/downloads/${fn}" download="${fn}">Download</a></td></tr>`
    )
    .join("");
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>ContextProof API &amp; CORS Docs</title>
<style>
  body { background:#ff0000; color:#ffffff; font-family:ui-sans-serif,system-ui,sans-serif; max-width:960px; margin:0 auto; padding:40px 20px; line-height:1.6; }
  h1,h2 { color:#fff; } h1 span { color:#000; background:#fff; padding:0 8px; border-radius:6px; }
  code, pre { background:rgba(0,0,0,0.25); border:1px solid rgba(255,255,255,0.25); border-radius:8px; padding:2px 6px; font-size:13px; color:#fff; }
  pre { padding:14px; overflow-x:auto; }
  table { width:100%; border-collapse:collapse; margin:16px 0; background:rgba(0,0,0,0.2); border-radius:10px; overflow:hidden; }
  th, td { text-align:left; padding:10px 12px; border-bottom:1px solid rgba(255,255,255,0.2); font-size:13px; }
  a { color:#fff; font-weight:600; text-decoration:underline; }
</style>
</head>
<body>
  <p><a href="/">← Back to ContextProof v${RELEASE_VERSION}</a></p>
  <h1>ContextProof Edge <span>/api/docs</span></h1>
  <p>Public static &amp; release distribution API at <code>${origin}</code>.</p>
  <h2>Rate Limit Policy (60 req/min Token Bucket)</h2>
  <p>Every response includes <code>X-RateLimit-Limit: 60</code>, <code>X-RateLimit-Remaining</code>, <code>X-RateLimit-Reset</code>, <code>RateLimit-Policy: 60;w=60</code>. Exceeding burst limits returns <code>429 Too Many Requests</code> with <code>Retry-After</code> (seconds).</p>
  <h2>CORS Headers</h2>
  <p>All <code>/api/*</code> and <code>/downloads/*</code> routes permit cross-origin browser reads via <code>Access-Control-Allow-Origin: *</code>, <code>Access-Control-Allow-Methods: GET, HEAD, OPTIONS</code>, and expose checksum &amp; rate-limit headers via <code>Access-Control-Expose-Headers</code>.</p>
  <h2>Download Artifacts</h2>
  <table><thead><tr><th>Path</th><th>Bytes</th><th>SHA-256</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table>
  <h2>Endpoints</h2>
  <pre>curl -i ${origin}/api/release
curl -i ${origin}/api/rate-limit
curl -H "Accept: application/json" ${origin}/api/docs
curl -LO ${origin}/downloads/contextproof-0.2.0-py3-none-any.whl</pre>
</body>
</html>`;
}

function buildReleaseManifest(origin) {
  return {
    name: "contextproof",
    version: RELEASE_VERSION,
    release_tag: RELEASE_TAG,
    github_release_url: `${GITHUB_BASE}/releases/tag/${RELEASE_TAG}`,
    rate_limit: {
      limit: BUCKET_CAPACITY,
      window_seconds: 60,
      strategy: "token-bucket",
      headers: ["X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset", "Retry-After"],
    },
    artifacts: Object.entries(ARTIFACTS).map(([filename, meta]) => ({
      filename,
      download_url: `${origin}/downloads/${filename}`,
      mirror_url: meta.upstream,
      content_type: meta.contentType,
      size_bytes: meta.size,
      sha256: meta.sha256,
    })),
  };
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;
    const nowMs = Date.now();
    const clientKey = getClientKey(request);

    if (request.method === "OPTIONS" && (path.startsWith("/downloads") || path.startsWith("/api/"))) {
      const rl = { allowed: true, ...inspectBucket(clientKey, nowMs) };
      const headers = new Headers({
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
        "Access-Control-Max-Age": "86400",
      });
      applyRateLimitHeaders(headers, rl);
      return new Response(null, { status: 204, headers });
    }

    if (path === "/api/docs") {
      const rl = consumeBucket(clientKey, nowMs);
      if (!rl.allowed) {
        return jsonResponse(
          { error: "Rate limit exceeded", retry_after_seconds: rl.retryAfter, limit: BUCKET_CAPACITY },
          429,
          rl
        );
      }
      const accept = request.headers.get("Accept") || "";
      const wantsJson = accept.includes("application/json") && !accept.includes("text/html");
      const cache = typeof caches !== "undefined" ? caches.default : null;
      const cacheKey = new Request(`${url.origin}/api/docs?fmt=${wantsJson ? "json" : "html"}`);
      if (cache) {
        const hit = await cache.match(cacheKey);
        if (hit) {
          const hitHdrs = new Headers(hit.headers);
          applyRateLimitHeaders(hitHdrs, rl);
          hitHdrs.set("X-Edge-Cache", "HIT");
          return new Response(hit.body, { status: hit.status, headers: hitHdrs });
        }
      }
      if (wantsJson) {
        const res = jsonResponse(buildDocsSpec(url.origin), 200, rl);
        res.headers.set("Cache-Control", "public, max-age=300");
        res.headers.set("Vary", "Accept");
        if (cache && ctx && typeof ctx.waitUntil === "function") {
          ctx.waitUntil(cache.put(cacheKey, res.clone()));
        }
        return res;
      }
      const headers = new Headers({
        "Content-Type": "text/html; charset=utf-8",
        "Cache-Control": "public, max-age=300",
        Vary: "Accept",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Expose-Headers":
          "X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset, RateLimit-Limit, RateLimit-Remaining, Retry-After",
      });
      applyRateLimitHeaders(headers, rl);
      const htmlResp = new Response(buildDocsHtml(url.origin), { status: 200, headers });
      if (cache && ctx && typeof ctx.waitUntil === "function") {
        ctx.waitUntil(cache.put(cacheKey, htmlResp.clone()));
      }
      return htmlResp;
    }

    if (path === "/api/rate-limit") {
      const state = inspectBucket(clientKey, nowMs);
      const rl = { allowed: state.retryAfter === 0, ...state };
      return jsonResponse(
        {
          limit: BUCKET_CAPACITY,
          remaining: rl.remaining,
          reset_epoch: rl.resetEpoch,
          window_seconds: 60,
          retry_after_seconds: rl.retryAfter,
          strategy: "token-bucket",
          scope: "downloads-and-release-api",
        },
        200,
        rl
      );
    }

    if (path === "/api/release" || path === "/downloads" || path === "/downloads/") {
      const rl = consumeBucket(clientKey, nowMs);
      if (!rl.allowed) {
        return jsonResponse(
          {
            error: "Rate limit exceeded",
            retry_after_seconds: rl.retryAfter,
            limit: BUCKET_CAPACITY,
            window_seconds: 60,
          },
          429,
          rl
        );
      }
      return jsonResponse(buildReleaseManifest(url.origin), 200, rl);
    }

    if (path.startsWith("/downloads/")) {
      const filename = decodeURIComponent(path.slice("/downloads/".length));
      const artifact = ARTIFACTS[filename];
      const rl = consumeBucket(clientKey, nowMs);
      if (!rl.allowed) {
        return jsonResponse(
          {
            error: "Download rate limit exceeded",
            filename,
            retry_after_seconds: rl.retryAfter,
            limit: BUCKET_CAPACITY,
          },
          429,
          rl
        );
      }
      if (!artifact) {
        return jsonResponse(
          {
            error: "Unknown release artifact",
            filename,
            available: Object.keys(ARTIFACTS),
          },
          404,
          rl
        );
      }

      const upstreamMethod = request.method === "HEAD" ? "HEAD" : "GET";
      const upstreamResp = await fetch(artifact.upstream, {
        method: upstreamMethod,
        redirect: "follow",
        cf: { cacheEverything: true, cacheTtl: 3600 },
      });

      if (!upstreamResp.ok) {
        return jsonResponse(
          {
            error: `Upstream release mirror returned HTTP ${upstreamResp.status}`,
            mirror_url: artifact.upstream,
          },
          502,
          rl
        );
      }

      const headers = new Headers();
      headers.set("Content-Type", artifact.contentType);
      headers.set("Content-Disposition", `attachment; filename="${filename}"`);
      headers.set("Cache-Control", "public, max-age=3600");
      headers.set("X-Content-Type-Options", "nosniff");
      headers.set("Access-Control-Allow-Origin", "*");
      headers.set(
        "Access-Control-Expose-Headers",
        "Content-Length, Content-Disposition, X-Checksum-SHA256, X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset, Retry-After"
      );
      const upstreamLen = upstreamResp.headers.get("Content-Length");
      if (upstreamLen) {
        headers.set("Content-Length", upstreamLen);
      } else if (artifact.size !== null) {
        headers.set("Content-Length", String(artifact.size));
      }
      if (artifact.sha256) {
        headers.set("X-Checksum-SHA256", artifact.sha256);
      }
      applyRateLimitHeaders(headers, rl);

      return new Response(upstreamMethod === "HEAD" ? null : upstreamResp.body, {
        status: 200,
        headers,
      });
    }

    if (path.startsWith("/api/")) {
      const rl = consumeBucket(clientKey, nowMs);
      return jsonResponse({ error: "Not Found", path }, rl.allowed ? 404 : 429, rl);
    }

    const assetResp = env.ASSETS
      ? await env.ASSETS.fetch(request)
      : new Response("Not Found", { status: 404 });

    const outHeaders = new Headers(assetResp.headers);
    const state = inspectBucket(clientKey, nowMs);
    applyRateLimitHeaders(outHeaders, { allowed: true, ...state });
    if (path === "/" || path === "/index.html") {
      outHeaders.set(
        "Link",
        '</downloads/contextproof-0.2.0-py3-none-any.whl>; rel="alternate"; type="application/octet-stream", </api/release>; rel="describedby"; type="application/json", </api/docs>; rel="service-doc"; type="text/html"'
      );
    }

    return new Response(assetResp.body, {
      status: assetResp.status,
      statusText: assetResp.statusText,
      headers: outHeaders,
    });
  },
};
