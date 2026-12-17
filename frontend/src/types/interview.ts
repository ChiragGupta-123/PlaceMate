import type { ExecutionPublicSummary, PublicProblemView } from "./code";
import type { Verdict } from "./report";

export type InterviewMode = "quick_fire" | "standard" | "deep_dive";
export type Difficulty = "easy" | "medium" | "hard";
export type InterviewPhase =
  | "intro"
  | "technical"
  | "coding"
  | "execution"
  | "follow_up"
  | "assessment"
  | "complete";

export type QuestionType =
  | "technical"
  | "coding"
  | "system_design"
  | "behavioral"
  | "follow_up";

export interface CreateInterviewRequest {
  candidate_name: string;
  target_company: string;
  target_role: string;
  interview_mode?: InterviewMode;
  difficulty?: Difficulty;
}

export interface RespondRequest {
  answer: string;
}

export interface InterviewStateResponse {
  session_id: string;
  candidate_name: string;
  target_company: string;
  target_role: string;
  interview_mode: InterviewMode | string;
  difficulty: Difficulty | string;
  interview_phase: InterviewPhase | string;
  current_turn: number;
  total_turns: number;
  current_question: string | null;
  current_question_type: QuestionType | string | null;
  current_problem_id: string | null;
  problem: PublicProblemView | null;
  execution_attempts: number;
  infra_retries: number;
  execution_result: ExecutionPublicSummary | null;
  is_complete: boolean;
}

export interface ChatMessage {
  id: string;
  role: "interviewer" | "candidate" | "system";
  content: string;
  questionType?: string | null;
  phase?: string;
  timestamp: string;
}

export interface SSEQuestionEvent {
  session_id: string;
  interview_phase: string;
  current_turn: number;
  total_turns: number;
  current_question: string | null;
  current_question_type: string | null;
  current_problem_id: string | null;
  problem: PublicProblemView | null;
}

export interface SSEExecutionEvent {
  session_id: string;
  execution_result: ExecutionPublicSummary | null;
  execution_attempts: number;
  infra_retries: number;
}

export interface SSEFollowUpEvent {
  session_id: string;
  current_question: string | null;
  current_question_type: string | null;
  follow_up_count: number;
  complexity_analysis: unknown;
}

export interface SSEReportReadyEvent {
  session_id: string;
  interview_phase: string;
  total_score: number;
  verdict: Verdict | string;
  is_complete: boolean;
}

export interface SSEDoneEvent {
  session_id: string;
  is_complete: boolean;
}

export interface SSEErrorEvent {
  detail: string;
}
