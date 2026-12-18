import { API_BASE_URL, API_V1_PREFIX } from "../constants";

export type ApiErrorKind = "http" | "network" | "timeout" | "unknown";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly kind: ApiErrorKind;
  readonly body?: unknown;

  constructor(
    status: number,
    detail: string,
    body?: unknown,
    kind: ApiErrorKind = "http",
  ) {
    super(detail || `Request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.kind = kind;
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
    // Keep status fallback when error body cannot be read.
  }

  return new ApiError(res.status, detail, body, "http");
}

export function toNetworkApiError(err: unknown): ApiError {
  if (err instanceof ApiError) {
    return err;
  }
  if (err instanceof DOMException && err.name === "AbortError") {
    return new ApiError(0, "Request timed out or was cancelled.", undefined, "timeout");
  }
  if (err instanceof Error && err.name === "AbortError") {
    return new ApiError(0, "Request timed out or was cancelled.", undefined, "timeout");
  }
  if (err instanceof TypeError) {
    return new ApiError(
      0,
      "Unable to reach the PlaceMate API server. Please check that the backend is running.",
      undefined,
      "network",
    );
  }
  return new ApiError(
    0,
    err instanceof Error ? err.message : "Unexpected network error",
    undefined,
    "unknown",
  );
}

export async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  options: ApiClientOptions = {},
): Promise<T> {
  const fetchImpl = options.fetchFn ?? fetch;
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res: Response;
  try {
    res = await fetchImpl(resolveApiUrl(path, options.baseUrl), {
      ...init,
      headers,
      signal: options.signal ?? init.signal,
    });
  } catch (err) {
    throw toNetworkApiError(err);
  }

  if (!res.ok) {
    throw await parseErrorResponse(res);
  }

  return (await res.json()) as T;
}
