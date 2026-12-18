import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  ApiError,
  checkHealth,
  createInterview,
  getInterview,
  getReport,
  resolveApiUrl,
  respondToInterview,
  submitCode,
} from "../api";
import { parseSseBuffer, streamCode, streamRespond, type InterviewStreamEvent } from "../stream";

function makeJsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeSseStreamResponse(chunks: string[], status = 200): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    status,
    headers: { "Content-Type": "text/event-stream" },
  });
}

describe("api client", () => {
  it("resolves backend v1 paths cleanly and never targets Judge0 directly", () => {
    const url = resolveApiUrl("/interviews/abc-123/code", "http://localhost:8000/api/v1/");
    assert.equal(url, "http://localhost:8000/api/v1/interviews/abc-123/code");
    assert.equal(url.includes("judge0"), false);
    assert.equal(url.includes("rapidapi"), false);
  });

  it("sends REST requests for health, create, get, respond, code, and report", async () => {
    const calls: Array<{ url: string; method: string; body?: string }> = [];

    const mockFetch: typeof fetch = async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const body = typeof init?.body === "string" ? init.body : undefined;
      calls.push({ url, method, body });

      if (url.endsWith("/health")) {
        return makeJsonResponse(200, { status: "ok" });
      }
      if (url.endsWith("/interviews") && method === "POST") {
        return makeJsonResponse(201, {
          session_id: "sess-1",
          candidate_name: "Ada",
          target_company: "Acme",
          target_role: "Backend Engineer",
          interview_mode: "standard",
          difficulty: "medium",
          interview_phase: "intro",
          current_turn: 1,
          total_turns: 5,
          current_question: "Tell me about yourself.",
          current_question_type: "technical",
          current_problem_id: null,
          problem: null,
          execution_attempts: 0,
          infra_retries: 0,
          execution_result: null,
          is_complete: false,
        });
      }
      if (url.endsWith("/interviews/sess-1") && method === "GET") {
        return makeJsonResponse(200, { session_id: "sess-1", is_complete: false });
      }
      if (url.endsWith("/interviews/sess-1/respond")) {
        return makeJsonResponse(200, { session_id: "sess-1", current_turn: 2 });
      }
      if (url.endsWith("/interviews/sess-1/code")) {
        return makeJsonResponse(200, {
          session_id: "sess-1",
          interview_phase: "execution",
          current_question: null,
          current_question_type: null,
          current_problem_id: "two_sum",
          execution_result: {
            status: "passed",
            passed_count: 2,
            total_count: 2,
            perf_ok: true,
            error: null,
            message: null,
            cpu_time_ms: 12,
            memory_kb: 1024,
          },
          execution_attempts: 1,
          infra_retries: 0,
          is_complete: false,
        });
      }
      if (url.endsWith("/interviews/sess-1/report")) {
        return makeJsonResponse(200, {
          session_id: "sess-1",
          company: "Acme",
          role: "Backend Engineer",
          rubric_scores: { problem_solving: 85 },
          total_score: 85,
          verdict: "hire",
          strengths: ["Clean code"],
          weaknesses: ["Edge cases"],
          code_not_scored: false,
          final_feedback: "Solid work.",
          created_at: null,
        });
      }
      return makeJsonResponse(404, { detail: "Not found" });
    };

    const opts = { baseUrl: "http://localhost:8000/api/v1", fetchFn: mockFetch };

    const health = await checkHealth(opts);
    assert.equal(health.status, "ok");

    const created = await createInterview(
      {
        candidate_name: "Ada",
        target_company: "Acme",
        target_role: "Backend Engineer",
      },
      opts,
    );
    assert.equal(created.session_id, "sess-1");

    const fetched = await getInterview("sess-1", opts);
    assert.equal(fetched.session_id, "sess-1");

    const responded = await respondToInterview("sess-1", { answer: "Ready" }, opts);
    assert.equal(responded.current_turn, 2);

    const codeResp = await submitCode(
      "sess-1",
      { code: "def two_sum(): pass", language: "python" },
      opts,
    );
    assert.equal(codeResp.execution_result?.status, "passed");

    const report = await getReport("sess-1", opts);
    assert.equal(report.verdict, "hire");

    assert.equal(calls.length, 6);
    assert.equal(calls[3].body, JSON.stringify({ answer: "Ready" }));
  });

  it("throws ApiError with status and detail on 404 and 409 responses", async () => {
    const mock404: typeof fetch = async () =>
      makeJsonResponse(404, { detail: "Interview session not found" });

    await assert.rejects(
      () => getInterview("missing-id", { fetchFn: mock404 }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.status, 404);
        assert.equal(err.detail, "Interview session not found");
        return true;
      },
    );

    const mock409: typeof fetch = async () =>
      makeJsonResponse(409, { detail: "Interview is not complete yet" });

    await assert.rejects(
      () => getReport("sess-1", { fetchFn: mock409 }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.status, 409);
        assert.equal(err.detail, "Interview is not complete yet");
        return true;
      },
    );
  });

  it("classifies network TypeError and AbortError cleanly into ApiError kinds", async () => {
    const networkFetch: typeof fetch = async () => {
      throw new TypeError("Failed to fetch");
    };

    await assert.rejects(
      () => checkHealth({ fetchFn: networkFetch }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.status, 0);
        assert.equal(err.kind, "network");
        return true;
      },
    );

    const abortFetch: typeof fetch = async () => {
      throw new DOMException("Aborted", "AbortError");
    };

    await assert.rejects(
      () => checkHealth({ fetchFn: abortFetch }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.kind, "timeout");
        return true;
      },
    );
  });
});

describe("SSE stream client", () => {
  it("keeps partial frames buffered across chunk boundaries", () => {
    const first = parseSseBuffer('event: question\r\ndata: {"session_id":"s1",');
    assert.equal(first.events.length, 0);
    assert.ok(first.rest.includes("event: question"));

    const second = parseSseBuffer(`${first.rest}"interview_phase":"technical"}\r\n\r\n`);
    assert.equal(second.events.length, 1);
    assert.equal(second.events[0].type, "question");
    assert.equal(second.events[0].data.session_id, "s1");
    assert.equal(second.rest, "");
  });

  it("streams respond events across split network chunks", async () => {
    const chunks = [
      'event: question\ndata: {"session_id":"s1","interview_phase":"technical",',
      '"current_turn":2,"total_turns":5,"current_question":"Explain CAP theorem.","current_question_type":"technical","current_problem_id":null,"problem":null}\n\n',
      'event: state\ndata: {"session_id":"s1","candidate_name":"Ada","target_company":"Acme","target_role":"SWE","interview_mode":"standard","difficulty":"medium","interview_phase":"technical","current_turn":2,"total_turns":5,"current_question":"Explain CAP theorem.","current_question_type":"technical","current_problem_id":null,"problem":null,"execution_attempts":0,"infra_retries":0,"execution_result":null,"is_complete":false}\n\n',
      'event: done\ndata: {"session_id":"s1","is_complete":false}\n\n',
    ];

    const received: InterviewStreamEvent[] = [];
    const mockFetch: typeof fetch = async () => makeSseStreamResponse(chunks, 200);

    await streamRespond(
      "s1",
      { answer: "My answer" },
      { onEvent: (evt) => received.push(evt) },
      { baseUrl: "http://localhost:8000/api/v1", fetchFn: mockFetch },
    );

    assert.deepEqual(
      received.map((e) => e.type),
      ["question", "state", "done"],
    );
    assert.equal(received[0].type, "question");
    if (received[0].type === "question") {
      assert.equal(received[0].data.current_question, "Explain CAP theorem.");
    }
  });

  it("streams code events including execution, follow_up, report_ready, and error", async () => {
    const chunks = [
      'event: execution\ndata: {"session_id":"s1","execution_result":{"status":"passed","passed_count":3,"total_count":3,"perf_ok":true,"error":null,"message":null,"cpu_time_ms":10,"memory_kb":512},"execution_attempts":1,"infra_retries":0}\n\n',
      'event: follow_up\ndata: {"session_id":"s1","current_question":"What is the time complexity?","current_question_type":"follow_up","follow_up_count":1,"complexity_analysis":null}\n\n',
      'event: report_ready\ndata: {"session_id":"s1","interview_phase":"complete","total_score":90,"verdict":"strong_hire","is_complete":true}\n\n',
      'event: done\ndata: {"session_id":"s1","is_complete":true}\n\n',
    ];

    const received: InterviewStreamEvent[] = [];
    const mockFetch: typeof fetch = async () => makeSseStreamResponse(chunks, 200);

    await streamCode(
      "s1",
      { code: "def solve(): return 1", language: "python" },
      { onEvent: (evt) => received.push(evt) },
      { baseUrl: "http://localhost:8000/api/v1", fetchFn: mockFetch },
    );

    assert.deepEqual(
      received.map((e) => e.type),
      ["execution", "follow_up", "report_ready", "done"],
    );
  });

  it("throws ApiError when SSE endpoint returns HTTP 409", async () => {
    const mockFetch: typeof fetch = async () =>
      makeJsonResponse(409, { detail: "Interview already complete" });

    await assert.rejects(
      () =>
        streamRespond(
          "s1",
          { answer: "hi" },
          { onEvent: () => {} },
          { fetchFn: mockFetch },
        ),
      (err: unknown) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.status, 409);
        assert.equal(err.detail, "Interview already complete");
        return true;
      },
    );
  });
});
