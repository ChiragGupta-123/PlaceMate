import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ensureSessionTimer,
  freezeSessionTimer,
  getDurationForMode,
  getRemainingTimerSeconds,
  readSessionHistory,
  readStoredJson,
  readThemePreference,
  upsertSessionHistory,
  writeStoredJson,
  writeThemePreference,
} from "@/lib/storage/safeStorage";

describe("safeStorage", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("maps interview mode enum strings to exact advisory countdown durations", () => {
    expect(getDurationForMode("quick_fire")).toBe(1800);
    expect(getDurationForMode("standard")).toBe(2700);
    expect(getDurationForMode("deep_dive")).toBe(3600);
    expect(getDurationForMode("unknown_mode")).toBe(2700);
  });

  it("stores and survives reload for advisory countdown timer start time", () => {
    const startMs = 1_700_000_000_000;
    const created = ensureSessionTimer("sess-1", "quick_fire", startMs);
    expect(created.durationSeconds).toBe(1800);
    expect(created.startedAtMs).toBe(startMs);

    // Calling again (e.g. after page reload) keeps original start timestamp
    const reloaded = ensureSessionTimer("sess-1", "quick_fire", startMs + 120_000);
    expect(reloaded.startedAtMs).toBe(startMs);
    expect(getRemainingTimerSeconds(reloaded, startMs + 120_000)).toBe(1680);

    // Freezing on completion stops further countdown
    const frozen = freezeSessionTimer("sess-1", startMs + 300_000);
    expect(frozen?.completedAtMs).toBe(startMs + 300_000);
    expect(getRemainingTimerSeconds(frozen!, startMs + 999_000)).toBe(1500);
  });

  it("fails safely in try/catch when localStorage throws", () => {
    vi.spyOn(window.localStorage, "getItem").mockImplementation(() => {
      throw new DOMException("Blocked", "SecurityError");
    });
    vi.spyOn(window.localStorage, "setItem").mockImplementation(() => {
      throw new DOMException("Quota exceeded", "QuotaExceededError");
    });

    expect(readStoredJson("k", { ok: true })).toEqual({ ok: true });
    expect(writeStoredJson("k", { ok: false })).toBe(false);
    expect(readThemePreference()).toBe("system");
    expect(writeThemePreference("dark")).toBe(false);
  });

  it("deduplicates and prepends stored session history", () => {
    upsertSessionHistory({
      sessionId: "s1",
      candidateName: "Ada",
      targetCompany: "Acme",
      targetRole: "SWE",
      mode: "standard",
      difficulty: "medium",
      createdAt: "2026-01-01T00:00:00Z",
      updatedAt: "2026-01-01T00:00:00Z",
      isComplete: false,
    });
    upsertSessionHistory({
      sessionId: "s2",
      candidateName: "Alan",
      targetCompany: "Beta",
      targetRole: "SRE",
      mode: "deep_dive",
      difficulty: "hard",
      createdAt: "2026-01-02T00:00:00Z",
      updatedAt: "2026-01-02T00:00:00Z",
      isComplete: true,
      totalScore: 88,
      verdict: "strong_hire",
    });

    const history = readSessionHistory();
    expect(history).toHaveLength(2);
    expect(history[0].sessionId).toBe("s2");
    expect(history[1].sessionId).toBe("s1");
  });
});
