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
  async fetch(request, env) {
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
        '</downloads/contextproof-0.2.0-py3-none-any.whl>; rel="alternate"; type="application/octet-stream", </api/release>; rel="describedby"; type="application/json"'
      );
    }

    return new Response(assetResp.body, {
      status: assetResp.status,
      statusText: assetResp.statusText,
      headers: outHeaders,
    });
  },
};
