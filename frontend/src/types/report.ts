export type Verdict = "strong_hire" | "hire" | "lean_no_hire" | "no_hire";

export interface ReportResponse {
  session_id: string;
  company: string;
  role: string;
  rubric_scores: Record<string, number>;
  total_score: number;
  verdict: Verdict;
  strengths: string[];
  weaknesses: string[];
  code_not_scored: boolean;
  final_feedback: string;
  created_at: string | null;
}
