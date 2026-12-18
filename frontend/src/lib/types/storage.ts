import type { Difficulty, InterviewMode } from "./interview";
import type { Verdict } from "./report";

export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

/**
 * Advisory client-side timer record stored per session in localStorage.
 * The backend enforces turn budgets rather than wall-clock cutoffs.
 */
export interface SessionTimerRecord {
  sessionId: string;
  mode: InterviewMode | string;
  durationSeconds: number;
  startedAtMs: number;
  completedAtMs?: number;
}

/**
 * Client-cached session summary for Dashboard history (G1), hydrated
 * against existing GET /interviews/{id} and GET /interviews/{id}/report endpoints.
 */
export interface StoredSessionSummary {
  sessionId: string;
  candidateName: string;
  targetCompany: string;
  targetRole: string;
  mode: InterviewMode | string;
  difficulty: Difficulty | string;
  createdAt: string;
  updatedAt: string;
  isComplete: boolean;
  totalScore?: number;
  verdict?: Verdict | string;
}

export interface CodeDraftRecord {
  sessionId: string;
  language: string;
  code: string;
  updatedAtMs: number;
}
