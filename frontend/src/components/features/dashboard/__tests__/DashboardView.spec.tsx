import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { DashboardView } from "@/components/features/dashboard/DashboardView";
import * as api from "@/lib/api";
import { upsertSessionHistory } from "@/lib/storage/safeStorage";

function renderDashboard() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <DashboardView />
    </QueryClientProvider>,
  );
}

describe("DashboardView (F2 + G1 localStorage hydration)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("shows empty state CTA when no interviews exist in localStorage", () => {
    renderDashboard();

    expect(screen.getByText("No interviews recorded yet")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /Start First Interview/i }),
    ).toHaveAttribute("href", "/setup");
  });

  it("renders stored sessions, hydrates scores from GET endpoints, and supports clearing history", async () => {
    const user = userEvent.setup();
    upsertSessionHistory({
      sessionId: "hist-1",
      candidateName: "Ada",
      targetCompany: "ExampleCorp",
      targetRole: "Backend Engineer",
      mode: "standard",
      difficulty: "medium",
      createdAt: "2026-12-17T00:00:00Z",
      updatedAt: "2026-12-17T00:00:00Z",
      isComplete: false,
    });

    vi.spyOn(api, "getInterview").mockResolvedValue({
      session_id: "hist-1",
      candidate_name: "Ada",
      target_company: "ExampleCorp",
      target_role: "Backend Engineer",
      interview_mode: "standard",
      difficulty: "medium",
      interview_phase: "complete",
      current_turn: 8,
      total_turns: 8,
      current_question: "",
      current_question_type: null,
      current_problem_id: null,
      problem: null,
      execution_attempts: 1,
      infra_retries: 0,
      execution_result: null,
      is_complete: true,
    });
    vi.spyOn(api, "getReport").mockResolvedValue({
      session_id: "hist-1",
      company: "ExampleCorp",
      role: "Backend Engineer",
      rubric_scores: { problem_solving: 90 },
      total_score: 90,
      verdict: "strong_hire",
      strengths: ["Fast"],
      weaknesses: [],
      code_not_scored: false,
      final_feedback: "Great job.",
      created_at: null,
    });

    renderDashboard();

    await waitFor(() => {
      expect(screen.getByText("Strong Hire")).toBeInTheDocument();
      expect(screen.getAllByText("90/100").length).toBeGreaterThanOrEqual(1);
    });

    await user.click(screen.getByRole("button", { name: /Clear History/i }));
    expect(screen.getByText("No interviews recorded yet")).toBeInTheDocument();
  });
});
