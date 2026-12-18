import { requestJson, type ApiClientOptions } from "./client";
import type { SubmitCodeRequest, SubmitCodeResponse } from "../types/code";
import type {
  CreateInterviewRequest,
  InterviewStateResponse,
  RespondRequest,
} from "../types/interview";
import type { ReportResponse } from "../types/report";

export async function checkHealth(
  options?: ApiClientOptions,
): Promise<{ status: string }> {
  return requestJson<{ status: string }>("/health", { method: "GET" }, options);
}

export async function createInterview(
  payload: CreateInterviewRequest,
  options?: ApiClientOptions,
): Promise<InterviewStateResponse> {
  return requestJson<InterviewStateResponse>(
    "/interviews",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    options,
  );
}

export async function getInterview(
  sessionId: string,
  options?: ApiClientOptions,
): Promise<InterviewStateResponse> {
  return requestJson<InterviewStateResponse>(
    `/interviews/${encodeURIComponent(sessionId)}`,
    { method: "GET" },
    options,
  );
}

export async function respondToInterview(
  sessionId: string,
  payload: RespondRequest,
  options?: ApiClientOptions,
): Promise<InterviewStateResponse> {
  return requestJson<InterviewStateResponse>(
    `/interviews/${encodeURIComponent(sessionId)}/respond`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    options,
  );
}

export async function submitCode(
  sessionId: string,
  payload: SubmitCodeRequest,
  options?: ApiClientOptions,
): Promise<SubmitCodeResponse> {
  return requestJson<SubmitCodeResponse>(
    `/interviews/${encodeURIComponent(sessionId)}/code`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    options,
  );
}

export async function getReport(
  sessionId: string,
  options?: ApiClientOptions,
): Promise<ReportResponse> {
  return requestJson<ReportResponse>(
    `/interviews/${encodeURIComponent(sessionId)}/report`,
    { method: "GET" },
    options,
  );
}
