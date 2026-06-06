import type { NextConfig } from "next";

// The dashboard talks to FastAPI on a separate origin (NEXT_PUBLIC_API_BASE_URL).
// CSP's `connect-src` has to allow that origin or every API call gets blocked
// by the browser. We derive it from the env at build time, fall back to
// localhost for `next dev` / production builds where the env isn't set.
const apiBaseUrl =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
const apiOrigin = (() => {
  try {
    return new URL(apiBaseUrl).origin;
  } catch {
    return "http://localhost:8000";
  }
})();
const isProd = process.env.NODE_ENV === "production";

// Next.js dev mode and React Refresh inject scripts and styles inline. A
// strict CSP that requires nonces breaks `next dev` and is awkward in the
// App Router without per-route plumbing — so we accept `'unsafe-inline'`
// for scripts in development and lock it down only in production. Even in
// prod we keep `'unsafe-inline'` for styles because Tailwind + shadcn
// inject CSS-in-JS at runtime; nonced styles would be the cleanest fix
// but tightening that further is a future hardening pass.
const csp = [
  "default-src 'self'",
  `connect-src 'self' ${apiOrigin}`,
  `script-src 'self'${isProd ? "" : " 'unsafe-inline' 'unsafe-eval'"}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "frame-ancestors 'none'",
  "form-action 'self'",
  "base-uri 'self'",
  "object-src 'none'",
].join("; ");

const securityHeaders = [
  // CSP is the workhorse — defends against XSS even if a vulnerable input
  // sneaks past React. `frame-ancestors 'none'` also covers clickjacking,
  // so `X-Frame-Options` below is just legacy-browser belt-and-suspenders.
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  // Don't leak the dashboard's URL path into Referer when users click out.
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Disable browser features the dashboard never uses. Reduces attack
  // surface if a malicious dep tries to grab the camera/mic/location.
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), payment=()",
  },
  // HSTS only makes sense over HTTPS. In dev (http://localhost) we'd
  // poison the browser's STS cache for ages, so guard it to prod.
  ...(isProd
    ? [
        {
          key: "Strict-Transport-Security",
          value: "max-age=63072000; includeSubDomains; preload",
        },
      ]
    : []),
];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The dashboard never depends on Next.js server features for business logic.
  // Flip `output: "export"` on for a fully static deploy (CDN/Nginx); all
  // pages are client components that talk to FastAPI directly.
  // output: "export",
  experimental: {
    typedRoutes: false,
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: securityHeaders,
      },
    ];
  },
};

export default nextConfig;
