import type { InterviewMode } from "./types/interview";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export const API_V1_PREFIX = "/api/v1";

export const MAX_EXECUTION_ATTEMPTS = 4;
export const MAX_INFRA_RETRIES = 2;

/**
 * Advisory client-side countdown durations in seconds mapped directly to backend
 * `InterviewMode` enum values (`backend/app/core/enums.py`).
 *
 * NOTE: The backend enforces turn budgets rather than wall-clock cutoffs, so
 * these durations are strictly advisory UI countdown aids.
 */
export const INTERVIEW_MODE_DURATIONS_S: Record<InterviewMode, number> = {
  quick_fire: 1800,
  standard: 2700,
  deep_dive: 3600,
};

export const INTERVIEW_PHASES = [
  { key: "intro", label: "Intro" },
  { key: "technical", label: "Technical" },
  { key: "coding", label: "Coding" },
  { key: "execution", label: "Execution" },
  { key: "follow_up", label: "Follow-up" },
  { key: "assessment", label: "Assessment" },
  { key: "complete", label: "Complete" },
] as const;

export const INTERVIEW_MODES = [
  {
    value: "quick_fire",
    label: "Quick Fire",
    durationMinutes: 30,
    turnsHint: "30 min advisory · 1 problem",
  },
  {
    value: "standard",
    label: "Standard",
    durationMinutes: 45,
    turnsHint: "45 min advisory · 2 core + 1 DSA",
  },
  {
    value: "deep_dive",
    label: "Deep Dive",
    durationMinutes: 60,
    turnsHint: "60 min advisory · 3 core + hard DSA",
  },
] as const;

export const DIFFICULTIES = [
  { value: "easy", label: "Easy" },
  { value: "medium", label: "Medium" },
  { value: "hard", label: "Hard" },
] as const;

export const SUPPORTED_LANGUAGES = [
  { value: "python", label: "Python 3" },
  { value: "javascript", label: "JavaScript" },
  { value: "typescript", label: "TypeScript" },
  { value: "java", label: "Java" },
  { value: "cpp", label: "C++" },
] as const;

export const DEFAULT_CODE_TEMPLATES: Record<string, string> = {
  python: "def solution():\n    # Write your solution here\n    pass\n",
  javascript: "function solution() {\n  // Write your solution here\n}\n",
  typescript: "function solution(): unknown {\n  // Write your solution here\n  return null;\n}\n",
  java: "class Solution {\n    // Write your solution here\n}\n",
  cpp: "// Write your solution here\n",
};

export const VERDICT_LABELS: Record<string, string> = {
  strong_hire: "Strong Hire",
  hire: "Hire",
  lean_no_hire: "Lean No Hire",
  no_hire: "No Hire",
};

/**
 * Enforced per-route First Load JS bundle budgets (in kB, compressed by Next.js).
 */
export const ROUTE_BUNDLE_BUDGET_KB = {
  shared: 95,
  landing: 105,
  setup: 125,
  dashboard: 130,
  interview: 130,
  report: 125,
} as const;
