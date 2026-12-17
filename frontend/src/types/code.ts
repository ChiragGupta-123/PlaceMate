export type ExecutionStatus =
  | "passed"
  | "failed"
  | "compile_error"
  | "runtime_error"
  | "time_limit_exceeded"
  | "memory_limit_exceeded"
  | "infra_error"
  | "not_evaluated"
  | "unsupported_language"
  | "invalid_submission";

export interface PublicExample {
  args: unknown[];
  expected: unknown;
}

export interface PublicProblemView {
  id: string;
  title: string;
  statement: string;
  function_name: string;
  difficulty: string;
  public_examples: PublicExample[];
}

export interface ExecutionPublicSummary {
  status: ExecutionStatus | string;
  passed_count: number;
  total_count: number;
  perf_ok: boolean | null;
  error: string | null;
  message: string | null;
  cpu_time_ms: number | null;
  memory_kb: number | null;
}

export interface SubmitCodeRequest {
  code: string;
  language?: string;
  answer?: string;
}

export interface SubmitCodeResponse {
  session_id: string;
  interview_phase: string;
  current_question: string | null;
  current_question_type: string | null;
  current_problem_id: string | null;
  execution_result: ExecutionPublicSummary | null;
  execution_attempts: number;
  infra_retries: number;
  is_complete: boolean;
}
