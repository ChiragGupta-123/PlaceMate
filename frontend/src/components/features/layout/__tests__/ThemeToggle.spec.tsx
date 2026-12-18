import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeToggle } from "@/components/features/layout/ThemeToggle";
import { useUiStore } from "@/store/uiStore";

function mockMatchMedia(prefersDark: boolean) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("dark") ? prefersDark : false,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

describe("ThemeToggle", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    useUiStore.setState({ theme: "system", resolvedTheme: "light" });
    mockMatchMedia(false);
  });

  it("respects system dark preference on mount and cycles light/dark/system", async () => {
    mockMatchMedia(true);
    const user = userEvent.setup();

    render(<ThemeToggle />);

    const btn = await screen.findByRole("button", { name: /Theme: System/i });
    expect(document.documentElement.classList.contains("dark")).toBe(true);

    // Cycle system -> light
    await user.click(btn);
    expect(screen.getByRole("button", { name: /Theme: Light/i })).toBeInTheDocument();
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem("placemate_theme")).toBe("light");

    // Cycle light -> dark
    await user.click(screen.getByRole("button", { name: /Theme: Light/i }));
    expect(screen.getByRole("button", { name: /Theme: Dark/i })).toBeInTheDocument();
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("placemate_theme")).toBe("dark");
  });
});
