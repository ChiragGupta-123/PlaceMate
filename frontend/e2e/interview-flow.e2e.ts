import { expect, test } from "@playwright/test";

test.describe("PlaceMate Mocked End-to-End Flow & Responsive Check", () => {
  test("navigates Landing -> Setup -> SplitWorkspace Submit -> Scorecard -> Dashboard cleanly across viewports", async ({
    page,
  }) => {
    let submittedCode = false;

    const initialSession = {
      session_id: "pw-sess-1",
      candidate_name: "Ada Lovelace",
      target_company: "ExampleCorp",
      target_role: "Backend Software Engineer",
      interview_mode: "standard",
      difficulty: "medium",
      interview_phase: "coding",
      current_turn: 3,
      total_turns: 6,
      current_question: "Implement two_sum in O(n) average time.",
      current_question_type: "coding",
      current_problem_id: "two_sum",
      problem: {
        id: "two_sum",
        title: "Two Sum",
        statement: "Return indices of two numbers that add up to target.",
        function_name: "two_sum",
        difficulty: "medium",
        public_examples: [{ args: [[2, 7, 11, 15], 9], expected: [0, 1] }],
      },
      execution_attempts: 0,
      infra_retries: 0,
      execution_result: null,
      is_complete: false,
    };

    const completedSession = {
      ...initialSession,
      interview_phase: "complete",
      execution_attempts: 1,
      execution_result: {
        status: "passed",
        passed_count: 4,
        total_count: 4,
        perf_ok: true,
        error: "",
        message: "All public and hidden checks passed.",
        cpu_time_ms: 14.2,
        memory_kb: 1024,
      },
      is_complete: true,
    };

    await page.route("**/api/v1/**", async (route) => {
      const url = route.request().url();
      const method = route.request().method();

      if (url.endsWith("/health")) {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ status: "ok" }),
        });
      }

      if (url.endsWith("/interviews") && method === "POST") {
        return route.fulfill({
          status: 201,
          contentType: "application/json",
          body: JSON.stringify(initialSession),
        });
      }

      if (url.endsWith("/interviews/pw-sess-1/stream/code") && method === "POST") {
        submittedCode = true;
        const sse = [
          `event: execution\ndata: ${JSON.stringify({
            session_id: "pw-sess-1",
            execution_result: completedSession.execution_result,
            execution_attempts: 1,
            infra_retries: 0,
          })}\n\n`,
          `event: report_ready\ndata: ${JSON.stringify({
            session_id: "pw-sess-1",
            interview_phase: "complete",
            total_score: 91,
            verdict: "strong_hire",
            is_complete: true,
          })}\n\n`,
          `event: state\ndata: ${JSON.stringify(completedSession)}\n\n`,
          `event: done\ndata: ${JSON.stringify({
            session_id: "pw-sess-1",
            is_complete: true,
          })}\n\n`,
        ].join("");

        return route.fulfill({
          status: 200,
          contentType: "text/event-stream",
          body: sse,
        });
      }

      if (url.endsWith("/interviews/pw-sess-1/report") && method === "GET") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            session_id: "pw-sess-1",
            company: "ExampleCorp",
            role: "Backend Software Engineer",
            rubric_scores: {
              problem_solving: 92,
              code_correctness: 95,
              communication: 86,
            },
            total_score: 91,
            verdict: "strong_hire",
            strengths: ["Optimal hash map approach"],
            weaknesses: ["Mention space complexity earlier"],
            code_not_scored: false,
            final_feedback: "Strong end-to-end technical screen.",
            created_at: "2026-12-18T00:00:00Z",
          }),
        });
      }

      if (url.endsWith("/interviews/pw-sess-1") && method === "GET") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(submittedCode ? completedSession : initialSession),
        });
      }

      return route.fulfill({
        status: 404,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Not mocked" }),
      });
    });

    // 1. Desktop landing page + HTTP security header verification
    await page.setViewportSize({ width: 1280, height: 800 });
    const homeResp = await page.goto("/");
    expect(homeResp?.headers()["x-frame-options"]).toBe("DENY");
    expect(homeResp?.headers()["x-content-type-options"]).toBe("nosniff");
    expect(homeResp?.headers()["content-security-policy"]).toContain("object-src 'none'");

    await expect(
      page.getByRole("heading", { name: /Practice realistic technical interviews/i }),
    ).toBeVisible();

    // Verify phone & tablet viewports have no horizontal overflow on landing
    for (const vp of [
      { width: 375, height: 812 },
      { width: 768, height: 1024 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(vp);
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 2,
      );
      expect(noOverflow).toBe(true);
    }

    // 2. Navigate to Setup -> Validate & Start Interview
    await page.getByRole("link", { name: /Start Mock Interview/i }).click();
    await expect(page).toHaveURL(/\/setup$/);
    await expect(page.getByText("API: online")).toBeVisible();

    await page.getByLabel("Candidate Name").fill("Ada Lovelace");
    await page.getByLabel("Target Company").fill("ExampleCorp");
    await page.getByLabel("Target Role").fill("Backend Software Engineer");
    await page.getByRole("button", { name: /Start Mock Interview/i }).click();

    // 3. Interview SplitWorkspace
    await expect(page).toHaveURL(/\/interview\/pw-sess-1$/);
    const editorPane = page.getByRole("region", {
      name: "Code editor and console pane",
    });
    await expect(page.getByText("Two Sum")).toBeVisible();
    await expect(editorPane.getByText("Attempt 0 of 4")).toBeVisible();

    // Submit code cleanly via confirmation modal and verify aggregate console result
    await page.getByRole("button", { name: /Submit code/i }).click();
    await expect(page.getByRole("dialog")).toContainText("attempt 1 of 4");
    await page.getByRole("button", { name: /Confirm Submit/i }).click();

    await expect(editorPane.getByText("4/4")).toBeVisible();
    await page.getByRole("link", { name: /Open Scorecard/i }).click();

    // 4. Scorecard -> Dashboard
    await expect(page).toHaveURL(/\/report\/pw-sess-1$/);
    await expect(page.getByText("Strong Hire")).toBeVisible();
    await expect(page.getByText("91/100")).toBeVisible();

    await page.getByRole("link", { name: "Dashboard" }).first().click();
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByText("ExampleCorp — Backend Software Engineer")).toBeVisible();
  });
});
