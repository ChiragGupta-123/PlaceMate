import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingState } from "@/components/ui/loading-state";
import { Tabs } from "@/components/ui/tabs";

describe("shared feedback & ARIA primitives", () => {
  it("renders accessible LoadingState and EmptyState", () => {
    render(
      <div>
        <LoadingState title="Connecting to API" description="Checking server health" />
        <EmptyState
          title="No sessions"
          description="Start an interview to see history."
        />
      </div>,
    );

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Connecting to API");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(screen.getByRole("heading", { name: "No sessions" })).toBeInTheDocument();
  });

  it("renders ErrorState alert and invokes retry handler", async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();

    render(<ErrorState message="Backend offline" onRetry={onRetry} />);

    expect(screen.getByRole("alert")).toHaveTextContent("Backend offline");
    await user.click(screen.getByRole("button", { name: /Try again/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("supports native WAI-ARIA keyboard navigation on Tabs", async () => {
    const user = userEvent.setup();

    render(
      <Tabs
        ariaLabel="Console output tabs"
        items={[
          { id: "summary", label: "Summary", content: <div>Summary body</div> },
          { id: "perf", label: "Performance", content: <div>Performance body</div> },
          { id: "logs", label: "Diagnostics", content: <div>Logs body</div> },
        ]}
      />,
    );

    const firstTab = screen.getByRole("tab", { name: "Summary" });
    expect(firstTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Summary body");

    firstTab.focus();
    await user.keyboard("{ArrowRight}");

    const secondTab = screen.getByRole("tab", { name: "Performance" });
    expect(secondTab).toHaveAttribute("aria-selected", "true");
    expect(secondTab).toHaveFocus();
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Performance body");

    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Diagnostics" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });
});
