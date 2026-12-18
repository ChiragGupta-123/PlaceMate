import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SetupForm } from "@/components/features/setup/SetupForm";
import * as api from "@/lib/api";
import { InterviewProvider } from "@/store/interviewStore";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

function renderSetup() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <InterviewProvider>
        <SetupForm />
      </InterviewProvider>
    </QueryClientProvider>,
  );
}

describe("SetupForm (F3)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    pushMock.mockReset();
    vi.restoreAllMocks();
    vi.spyOn(api, "checkHealth").mockResolvedValue({ status: "ok" });
  });

  it("validates blank required fields and explains mode inclusions", async () => {
    const user = userEvent.setup();
    renderSetup();

    // Selecting Deep Dive updates summary panel
    await user.click(screen.getByRole("button", { name: /Deep Dive/i }));
    expect(
      screen.getByText(/Selected: Deep Dive \(60 min advisory\)/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Harder coding evaluation")).toBeInTheDocument();

    // Submitting blank form displays inline errors and blocks API call
    const createSpy = vi.spyOn(api, "createInterview");
    await user.click(screen.getByRole("button", { name: /Start Mock Interview/i }));

    expect(screen.getByText("Enter your candidate name.")).toBeInTheDocument();
    expect(screen.getByText("Enter a target company.")).toBeInTheDocument();
    expect(screen.getByText("Enter a target role.")).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();
  });

  it("submits valid parameters and navigates to the interview workspace", async () => {
    const user = userEvent.setup();
    const createSpy = vi.spyOn(api, "createInterview").mockResolvedValue({
      session_id: "new-sess-42",
      candidate_name: "Ada Lovelace",
      target_company: "ExampleCorp",
      target_role: "Backend Software Engineer",
      interview_mode: "quick_fire",
      difficulty: "hard",
      interview_phase: "intro",
      current_turn: 1,
      total_turns: 4,
      current_question: "Tell me about your backend work.",
      current_question_type: "behavioral",
      current_problem_id: null,
      problem: null,
      execution_attempts: 0,
      infra_retries: 0,
      execution_result: null,
      is_complete: false,
    });

    renderSetup();

    await user.type(screen.getByLabelText("Candidate Name"), "Ada Lovelace");
    await user.click(screen.getByRole("button", { name: "ExampleCorp" }));
    await user.click(screen.getByRole("button", { name: "Backend Software Engineer" }));
    await user.click(screen.getByRole("button", { name: /Quick Fire/i }));
    await user.click(screen.getByRole("button", { name: "Hard" }));
    await user.click(screen.getByRole("button", { name: /Start Mock Interview/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith({
        candidate_name: "Ada Lovelace",
        target_company: "ExampleCorp",
        target_role: "Backend Software Engineer",
        interview_mode: "quick_fire",
        difficulty: "hard",
      });
      expect(pushMock).toHaveBeenCalledWith("/interview/new-sess-42");
    });
  });
});
