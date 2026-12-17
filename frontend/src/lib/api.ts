import { API_BASE_URL, API_V1_PREFIX } from "./constants";
import type { SubmitCodeRequest, SubmitCodeResponse } from "../types/code";
import type {
  CreateInterviewRequest,
  InterviewStateResponse,
  RespondRequest,
} from "../types/interview";
import type { ReportResponse } from "../types/report";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly body?: unknown;

  constructor(status: number, detail: string, body?: unknown) {
    super(detail || `Request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.body = body;
  }
}

export interface ApiClientOptions {
  baseUrl?: string;
  fetchFn?: typeof fetch;
  signal?: AbortSignal;
}

export function resolveApiUrl(path: string, baseUrl?: string): string {
  const root = (baseUrl ?? `${API_BASE_URL}${API_V1_PREFIX}`).replace(/\/+$/, "");
  const suffix = path.startsWith("/") ? path : `/${path}`;
  return `${root}${suffix}`;
}

export async function parseErrorResponse(res: Response): Promise<ApiError> {
  let detail = `HTTP ${res.status} ${res.statusText}`.trim();
  let body: unknown;

  try {
    const text = await res.text();
    if (text) {
      try {
        body = JSON.parse(text) as unknown;
        if (body && typeof body === "object" && "detail" in body) {
          const rawDetail = (body as { detail: unknown }).detail;
          if (typeof rawDetail === "string") {
            detail = rawDetail;
          } else if (rawDetail !== undefined) {
            detail = JSON.stringify(rawDetail);
          }
        } else {
          detail = text;
        }
      } catch {
        detail = text;
      }
    }
  } catch {
    // Keep status-based fallback message when body cannot be read.
  }

  return new ApiError(res.status, detail, body);
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  options: ApiClientOptions = {},
): Promise<T> {
  const fetchImpl = options.fetchFn ?? fetch;
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetchImpl(resolveApiUrl(path, options.baseUrl), {
    ...init,
    headers,
    signal: options.signal ?? init.signal,
  });

  if (!res.ok) {
    throw await parseErrorResponse(res);
  }

  return (await res.json()) as T;
}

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
