import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { describe, expect, it } from "vitest";
import { ROUTE_BUNDLE_BUDGET_KB } from "@/lib/constants";

interface NextConfigShape {
  output?: string;
  headers: () => Promise<
    Array<{ source: string; headers: Array<{ key: string; value: string }> }>
  >;
}

describe("Security headers (CSP) & bundle budgets (F6/F7)", () => {
  it("defines CSP with exact pre-hydration theme SHA-256 hash and hardening headers", async () => {
    const layoutSource = fs.readFileSync(
      path.resolve(process.cwd(), "src/app/layout.tsx"),
      "utf-8",
    );
    const match = layoutSource.match(/const THEME_INIT_SCRIPT = `([\s\S]*?)`;/);
    expect(match).not.toBeNull();
    const hash = crypto
      .createHash("sha256")
      .update(match![1], "utf-8")
      .digest("base64");

    const configPath = path.resolve(process.cwd(), "next.config.mjs");
    const configSource = fs.readFileSync(configPath, "utf-8");
    expect(configSource).toContain(`'sha256-${hash}'`);

    const prevEnv = process.env.NODE_ENV;
    (process.env as Record<string, string | undefined>).NODE_ENV = "production";
    try {
      const configUrl = `${pathToFileURL(configPath).href}?prod=1`;
      const nextConfigMod = (await import(/* @vite-ignore */ configUrl)) as {
        default: NextConfigShape;
      };
      const nextConfig = nextConfigMod.default;

      expect(nextConfig.output).toBe("standalone");
      const rules = await nextConfig.headers();
      expect(rules.length).toBeGreaterThanOrEqual(1);

      const headerMap = new Map(
        rules[0].headers.map((h) => [h.key.toLowerCase(), h.value]),
      );
      expect(headerMap.get("x-frame-options")).toBe("DENY");
      expect(headerMap.get("x-content-type-options")).toBe("nosniff");
      expect(headerMap.get("referrer-policy")).toBe("strict-origin-when-cross-origin");
      expect(headerMap.get("permissions-policy")).toBe(
        "camera=(), microphone=(), geolocation=()",
      );

      const csp = headerMap.get("content-security-policy") ?? "";
      expect(csp).toContain("default-src 'self'");
      expect(csp).toContain("base-uri 'self'");
      expect(csp).toContain("object-src 'none'");
      expect(csp).toContain("frame-ancestors 'none'");
      expect(csp).toContain("form-action 'self'");
      expect(csp).not.toContain("'unsafe-eval'");
      // Mixing 'sha256-...' with 'unsafe-inline' causes browsers to ignore
      // 'unsafe-inline' and block Next.js static __next_f hydration scripts.
      expect(csp).not.toMatch(/'sha256-.*'unsafe-inline'|'unsafe-inline'.*'sha256-/);
    } finally {
      (process.env as Record<string, string | undefined>).NODE_ENV = prevEnv;
    }
  });

  it("declares strict per-route First Load JS bundle budgets", () => {
    expect(ROUTE_BUNDLE_BUDGET_KB.shared).toBeLessThanOrEqual(95);
    expect(ROUTE_BUNDLE_BUDGET_KB.landing).toBeLessThanOrEqual(105);
    expect(ROUTE_BUNDLE_BUDGET_KB.setup).toBeLessThanOrEqual(125);
    expect(ROUTE_BUNDLE_BUDGET_KB.dashboard).toBeLessThanOrEqual(130);
    expect(ROUTE_BUNDLE_BUDGET_KB.interview).toBeLessThanOrEqual(130);
    expect(ROUTE_BUNDLE_BUDGET_KB.report).toBeLessThanOrEqual(125);
  });
});
