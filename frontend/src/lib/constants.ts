export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export const API_V1_PREFIX = "/api/v1";

export const MAX_EXECUTION_ATTEMPTS = 4;
export const MAX_INFRA_RETRIES = 2;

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
  { value: "quick_fire", label: "Quick Fire", turnsHint: "~3 turns" },
  { value: "standard", label: "Standard", turnsHint: "~5 turns" },
  { value: "deep_dive", label: "Deep Dive", turnsHint: "~8 turns" },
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
