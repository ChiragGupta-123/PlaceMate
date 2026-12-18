import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { CountdownTimer } from "@/components/features/workspace/CountdownTimer";

describe("CountdownTimer", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("initializes by interview mode and resumes remaining countdown across reloads", () => {
    const startMs = 1_700_000_000_000;
    vi.setSystemTime(startMs);

    const { unmount } = render(
      <CountdownTimer sessionId="timer-sess-1" mode="quick_fire" isComplete={false} />,
    );
    expect(screen.getByText("30:00")).toBeInTheDocument();
    expect(screen.getByText("Advisory")).toBeInTheDocument();

    // Simulate reload 5 minutes later
    unmount();
    vi.setSystemTime(startMs + 300_000);

    render(
      <CountdownTimer sessionId="timer-sess-1" mode="quick_fire" isComplete={false} />,
    );
    expect(screen.getByText("25:00")).toBeInTheDocument();
  });
});
