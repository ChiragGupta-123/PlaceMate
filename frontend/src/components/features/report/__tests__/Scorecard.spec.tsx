import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { buildMarkdownReport } from "@/components/features/report/ScorecardActions";
import { Scorecard } from "@/components/report/Scorecard";
import type { ReportResponse } from "@/lib/types/report";

const SAMPLE_REPORT: ReportResponse = {
  session_id: "rep-123",
  company: "ExampleCorp",
  role: "Backend Engineer",
  rubric_scores: {
    problem_solving: 85,
    code_correctness: 0,
    communication: 90,
  },
  total_score: 82,
  verdict: "hire",
  strengths: ["Clear problem decomposition"],
  weaknesses: ["Verify edge inputs sooner"],
  code_not_scored: true,
  final_feedback: "Strong technical discussion despite sandbox outage.",
  created_at: "2026-12-18T00:00:00Z",
};

describe("Scorecard & Report (F5)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders score, verdict, category breakdown, and code_not_scored banner without leaking weights", () => {
    render(<Scorecard report={SAMPLE_REPORT} />);

    expect(screen.getByText("ExampleCorp — Backend Engineer")).toBeInTheDocument();
    expect(screen.getByText("82")).toBeInTheDocument();
    expect(screen.getByText("Hire")).toBeInTheDocument();
    expect(screen.getByText("Not scored (technical problem)")).toBeInTheDocument();
    expect(screen.getByText("Problem Solving")).toBeInTheDocument();
    expect(screen.queryByText(/max_score/i)).not.toBeInTheDocument();
  });

  it("builds sanitized Markdown report and triggers download & print", async () => {
    const user = userEvent.setup();
    const createObjectUrl = vi.fn().mockReturnValue("blob:mock-report");
    const revokeObjectUrl = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {
      value: createObjectUrl,
      configurable: true,
      writable: true,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      value: revokeObjectUrl,
      configurable: true,
      writable: true,
    });
    const printSpy = vi.fn();
    Object.defineProperty(window, "print", {
      value: printSpy,
      configurable: true,
      writable: true,
    });

    const md = buildMarkdownReport(SAMPLE_REPORT);
    expect(md).toContain("# PlaceMate Interview Scorecard");
    expect(md).toContain("Not scored (technical problem)");

    render(<Scorecard report={SAMPLE_REPORT} />);

    await user.click(screen.getByRole("button", { name: /Download Report/i }));
    expect(createObjectUrl).toHaveBeenCalledTimes(1);
    expect(revokeObjectUrl).toHaveBeenCalledWith("blob:mock-report");

    await user.click(screen.getByRole("button", { name: /Print Scorecard/i }));
    expect(printSpy).toHaveBeenCalledTimes(1);
  });
});
