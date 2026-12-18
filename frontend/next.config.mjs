/** @type {import('next').NextConfig} */
const isDev = process.env.NODE_ENV !== "production";

// CSP Review note:
// Documented pre-hydration theme script digest: 'sha256-NLlVSLHrdElqYh22XzNq6uRXnl4epnd2hi27gzZ8v2I='
// Static App Router builds (output: "standalone") emit un-hashed inline
// self.__next_f scripts; per W3C CSP Level 2+, placing a hash in script-src
// disables 'unsafe-inline' and blocks Next.js hydration. Until per-request
// nonce middleware replaces static prerendering, headers permit 'unsafe-inline'
// (with 'unsafe-eval' strictly limited to local development mode).
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "base-uri 'self'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""} https://cdn.jsdelivr.net`,
  "worker-src 'self' blob:",
  "connect-src 'self' http://localhost:8000 http://127.0.0.1:8000 https://cdn.jsdelivr.net",
].join("; ");

const nextConfig = {
  reactStrictMode: true,
  output: "standalone",
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          {
            key: "Content-Security-Policy",
            value: CONTENT_SECURITY_POLICY,
          },
          {
            key: "X-Content-Type-Options",
            value: "nosniff",
          },
          {
            key: "X-Frame-Options",
            value: "DENY",
          },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
