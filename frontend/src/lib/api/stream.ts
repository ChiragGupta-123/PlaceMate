import {
  parseErrorResponse,
  resolveApiUrl,
  toNetworkApiError,
  type ApiClientOptions,
} from "./client";
import type { SubmitCodeRequest } from "../types/code";
import type {
  InterviewStateResponse,
  RespondRequest,
  SSEDoneEvent,
  SSEErrorEvent,
  SSEExecutionEvent,
  SSEFollowUpEvent,
  SSEQuestionEvent,
  SSEReportReadyEvent,
} from "../types/interview";

export type InterviewStreamEvent =
  | { type: "question"; data: SSEQuestionEvent }
  | { type: "execution"; data: SSEExecutionEvent }
  | { type: "follow_up"; data: SSEFollowUpEvent }
  | { type: "report_ready"; data: SSEReportReadyEvent }
  | { type: "state"; data: InterviewStateResponse }
  | { type: "done"; data: SSEDoneEvent }
  | { type: "error"; data: SSEErrorEvent };

export interface StreamHandlers {
  onEvent: (event: InterviewStreamEvent) => void;
}

const KNOWN_EVENTS = new Set<InterviewStreamEvent["type"]>([
  "question",
  "execution",
  "follow_up",
  "report_ready",
  "state",
  "done",
  "error",
]);

function parseSingleSseFrame(rawFrame: string): InterviewStreamEvent | null {
  const lines = rawFrame.split("\n");
  let eventName = "";
  const dataLines: string[] = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) {
      continue;
    }
    if (line.startsWith("event:")) {
      eventName = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      const value = line.slice("data:".length);
      dataLines.push(value.startsWith(" ") ? value.slice(1) : value);
    }
  }

  if (!eventName || dataLines.length === 0) {
    return null;
  }

  if (!KNOWN_EVENTS.has(eventName as InterviewStreamEvent["type"])) {
    return null;
  }

  const rawData = dataLines.join("\n");
  try {
    const parsed = JSON.parse(rawData) as unknown;
    return {
      type: eventName as InterviewStreamEvent["type"],
      data: parsed as never,
    };
  } catch {
    return {
      type: "error",
      data: { detail: `Invalid JSON in '${eventName}' event` },
    };
  }
}

export function parseSseBuffer(buffer: string): {
  events: InterviewStreamEvent[];
  rest: string;
} {
  const normalized = buffer.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const blocks = normalized.split("\n\n");
  const rest = blocks.pop() ?? "";
  const events: InterviewStreamEvent[] = [];

  for (const block of blocks) {
    const trimmed = block.trim();
    if (!trimmed) {
      continue;
    }
    const parsed = parseSingleSseFrame(trimmed);
    if (parsed) {
      events.push(parsed);
    }
  }

  return { events, rest };
}

async function streamPost(
  path: string,
  payload: unknown,
  handlers: StreamHandlers,
  options: ApiClientOptions = {},
): Promise<void> {
  const fetchImpl = options.fetchFn ?? fetch;
  let res: Response;

  try {
    res = await fetchImpl(resolveApiUrl(path, options.baseUrl), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify(payload),
      signal: options.signal,
    });
  } catch (err) {
    throw toNetworkApiError(err);
  }

  if (!res.ok) {
    throw await parseErrorResponse(res);
  }

  if (!res.body) {
    throw new Error("Streaming response body is unavailable");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      const { events, rest } = parseSseBuffer(buffer);
      buffer = rest;
      for (const evt of events) {
        handlers.onEvent(evt);
      }
    }

    buffer += decoder.decode();
    if (buffer.trim()) {
      const { events } = parseSseBuffer(`${buffer}\n\n`);
      for (const evt of events) {
        handlers.onEvent(evt);
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export async function streamRespond(
  sessionId: string,
  payload: RespondRequest,
  handlers: StreamHandlers,
  options?: ApiClientOptions,
): Promise<void> {
  await streamPost(
    `/interviews/${encodeURIComponent(sessionId)}/stream/respond`,
    payload,
    handlers,
    options,
  );
}

export async function streamCode(
  sessionId: string,
  payload: SubmitCodeRequest,
  handlers: StreamHandlers,
  options?: ApiClientOptions,
): Promise<void> {
  await streamPost(
    `/interviews/${encodeURIComponent(sessionId)}/stream/code`,
    payload,
    handlers,
    options,
  );
}
