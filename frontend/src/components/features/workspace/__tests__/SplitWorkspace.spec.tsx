import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { MonacoEditorPaneProps } from "@/components/features/workspace/MonacoEditorPane";
import { SplitWorkspace } from "@/components/features/workspace/SplitWorkspace";
import type { InterviewStateResponse } from "@/lib/types/interview";

vi.mock("@/components/features/workspace/LazyMonacoEditor", () => ({
  LazyMonacoEditor: ({
    value,
    onChange,
    onRequestSubmit,
  }: MonacoEditorPaneProps) => (
    <textarea
      aria-label="Mock Monaco Editor"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
          onRequestSubmit?.();
        }
      }}
    />
  ),
}));

const BASE_SESSION: InterviewStateResponse = {
  session_id: "ws-sess-1",
  candidate_name: "Ada",
  target_company: "Acme",
  target_role: "Backend Engineer",
  interview_mode: "standard",
  difficulty: "medium",
  interview_phase: "coding",
  current_turn: 4,
  total_turns: 8,
  current_question: "Implement two_sum in O(n).",
  current_question_type: "coding",
  current_problem_id: "two_sum",
  problem: {
    id: "two_sum",
    title: "Two Sum",
    statement: "Find two indices that sum to target.",
    function_name: "two_sum",
    difficulty: "medium",
    public_examples: [{ args: [[2, 7, 11, 15], 9], expected: [0, 1] }],
  },
  execution_attempts: 1,
  infra_retries: 0,
  execution_result: null,
  is_complete: false,
};

describe("SplitWorkspace", () => {
  it("has Submit-only button (no fake Run), switches tabs, resizes separator via keyboard, and confirms submit", async () => {
    const user = userEvent.setup();
    const onSubmitCode = vi.fn();

    render(
      <SplitWorkspace
        session={BASE_SESSION}
        messages={[]}
        isStreaming={false}
        error={null}
        code="def two_sum(nums, target):\n    return []"
        language="python"
        canSubmit={true}
        isSubmittingCode={false}
        draftSavedAtMs={1_700_000_000_000}
        onCodeChange={vi.fn()}
        onLanguageChange={vi.fn()}
        onSendMessage={vi.fn()}
        onSubmitCode={onSubmitCode}
      />,
    );

    // G2: Submit-only + Attempt 1 of 4 visible; no "Run Code" button
    expect(screen.queryByRole("button", { name: /Run Code/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Attempt/i)).toHaveTextContent("Attempt 1 of 4");
    expect(screen.getByText("Draft saved")).toBeInTheDocument();

    // Resizable separator supports keyboard arrows
    const separator = screen.getByRole("separator", { name: /Resize workspace panes/i });
    expect(separator).toHaveAttribute("aria-valuenow", "44");
    separator.focus();
    await user.keyboard("{ArrowRight}");
    expect(separator).toHaveAttribute("aria-valuenow", "48");

    // Left pane switches from Problem to Conversation
    await user.click(screen.getByRole("tab", { name: /Conversation/i }));
    expect(screen.getByRole("heading", { name: "Interview Conversation" })).toBeInTheDocument();

    // Clicking Submit Code opens confirmation dialog, then invokes onSubmitCode
    await user.click(screen.getByRole("button", { name: /Submit code/i }));
    expect(screen.getByRole("dialog")).toHaveTextContent("attempt 2 of 4");
    await user.click(screen.getByRole("button", { name: /Confirm Submit/i }));
    expect(onSubmitCode).toHaveBeenCalledTimes(1);
  });
});
