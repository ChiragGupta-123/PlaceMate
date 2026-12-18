import { INTERVIEW_MODE_DURATIONS_S } from "../constants";
import type { InterviewMode } from "../types/interview";
import type {
  CodeDraftRecord,
  SessionTimerRecord,
  StoredSessionSummary,
  ThemePreference,
} from "../types/storage";

export const STORAGE_KEYS = {
  theme: "placemate_theme",
  history: "placemate_sessions_v1",
  timerPrefix: "placemate_timer_",
  draftPrefix: "placemate_draft_",
} as const;

const MAX_STORED_SESSIONS = 50;

function getStorage(): Storage | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function readStoredJson<T>(key: string, fallback: T): T {
  const storage = getStorage();
  if (!storage) {
    return fallback;
  }
  try {
    const raw = storage.getItem(key);
    if (!raw) {
      return fallback;
    }
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function writeStoredJson(key: string, value: unknown): boolean {
  const storage = getStorage();
  if (!storage) {
    return false;
  }
  try {
    storage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

export function removeStoredKey(key: string): boolean {
  const storage = getStorage();
  if (!storage) {
    return false;
  }
  try {
    storage.removeItem(key);
    return true;
  } catch {
    return false;
  }
}

export function readThemePreference(): ThemePreference {
  const storage = getStorage();
  if (!storage) {
    return "system";
  }
  try {
    const raw = storage.getItem(STORAGE_KEYS.theme);
    if (raw === "light" || raw === "dark" || raw === "system") {
      return raw;
    }
    return "system";
  } catch {
    return "system";
  }
}

export function writeThemePreference(theme: ThemePreference): boolean {
  const storage = getStorage();
  if (!storage) {
    return false;
  }
  try {
    storage.setItem(STORAGE_KEYS.theme, theme);
    return true;
  } catch {
    return false;
  }
}

export function getDurationForMode(mode: string): number {
  if (mode in INTERVIEW_MODE_DURATIONS_S) {
    return INTERVIEW_MODE_DURATIONS_S[mode as InterviewMode];
  }
  return INTERVIEW_MODE_DURATIONS_S.standard;
}

/**
 * Initialize or retrieve the advisory client-side countdown start timestamp
 * for `sessionId` in localStorage so reloads preserve elapsed countdown time.
 *
 * NOTE: Client-side advisory timer only — the backend tracks turn budgets and
 * never stops sessions based on wall-clock time.
 */
export function ensureSessionTimer(
  sessionId: string,
  mode: string,
  nowMs: number = Date.now(),
): SessionTimerRecord {
  const key = `${STORAGE_KEYS.timerPrefix}${sessionId}`;
  const existing = readStoredJson<SessionTimerRecord | null>(key, null);
  if (
    existing &&
    existing.sessionId === sessionId &&
    typeof existing.startedAtMs === "number" &&
    typeof existing.durationSeconds === "number"
  ) {
    return existing;
  }

  const record: SessionTimerRecord = {
    sessionId,
    mode,
    durationSeconds: getDurationForMode(mode),
    startedAtMs: nowMs,
  };
  writeStoredJson(key, record);
  return record;
}

export function freezeSessionTimer(
  sessionId: string,
  nowMs: number = Date.now(),
): SessionTimerRecord | null {
  const key = `${STORAGE_KEYS.timerPrefix}${sessionId}`;
  const existing = readStoredJson<SessionTimerRecord | null>(key, null);
  if (!existing) {
    return null;
  }
  if (typeof existing.completedAtMs === "number") {
    return existing;
  }
  const updated: SessionTimerRecord = { ...existing, completedAtMs: nowMs };
  writeStoredJson(key, updated);
  return updated;
}

export function getRemainingTimerSeconds(
  record: SessionTimerRecord,
  nowMs: number = Date.now(),
): number {
  const effectiveNow =
    typeof record.completedAtMs === "number" ? record.completedAtMs : nowMs;
  const elapsedSeconds = Math.max(
    0,
    Math.floor((effectiveNow - record.startedAtMs) / 1000),
  );
  return Math.max(0, record.durationSeconds - elapsedSeconds);
}

export function readSessionHistory(): StoredSessionSummary[] {
  const list = readStoredJson<StoredSessionSummary[]>(STORAGE_KEYS.history, []);
  return Array.isArray(list) ? list : [];
}

export function upsertSessionHistory(
  entry: StoredSessionSummary,
): StoredSessionSummary[] {
  const current = readSessionHistory().filter(
    (item) => item.sessionId !== entry.sessionId,
  );
  const next = [entry, ...current].slice(0, MAX_STORED_SESSIONS);
  writeStoredJson(STORAGE_KEYS.history, next);
  return next;
}

export function readCodeDraft(sessionId: string): CodeDraftRecord | null {
  return readStoredJson<CodeDraftRecord | null>(
    `${STORAGE_KEYS.draftPrefix}${sessionId}`,
    null,
  );
}

export function writeCodeDraft(record: CodeDraftRecord): boolean {
  return writeStoredJson(`${STORAGE_KEYS.draftPrefix}${record.sessionId}`, record);
}
