import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConsoleTabs } from "@/components/features/workspace/ConsoleTabs";

describe("ConsoleTabs (G3 strict aggregate output)", () => {
  it("renders aggregate counts, perf telemetry, and not_evaluated alert without hidden inputs", async () => {
    const user = userEvent.setup();

    render(
      <ConsoleTabs
        executionAttempts={2}
        infraRetries={3}
        result={{
          status: "not_evaluated",
          passed_count: 1,
          total_count: 4,
          perf_ok: false,
          error: "",
          message: "Sandbox timeout exceeded.",
          cpu_time_ms: 42.5,
          memory_kb: 2048,
        }}
      />,
    );

    expect(screen.getByText("Not scored (technical problem)")).toBeInTheDocument();
    expect(screen.getByText("1/4")).toBeInTheDocument();
    expect(screen.queryByText(/hidden_tests/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Hidden Suite/i }));
    expect(screen.getByText(/Private Test Suite Status: Not Evaluated/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Performance/i }));
    expect(screen.getByText("Suboptimal")).toBeInTheDocument();
    expect(screen.getByText("42.5 ms")).toBeInTheDocument();
    expect(screen.getByText("2048 KB")).toBeInTheDocument();
  });
});
