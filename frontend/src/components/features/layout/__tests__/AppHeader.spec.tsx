import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AppHeader } from "@/components/features/layout/AppHeader";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
}));

describe("AppHeader", () => {
  beforeEach(() => {
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation(() => ({
        matches: false,
        media: "",
        onchange: null,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        addListener: vi.fn(),
        removeListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });
  });

  it("renders PlaceMate branding, active route landmark, and mobile menu toggle", async () => {
    const user = userEvent.setup();
    render(<AppHeader />);

    expect(screen.getByRole("link", { name: /PlaceMate/i })).toHaveAttribute("href", "/");
    const nav = screen.getByRole("navigation", { name: /Primary navigation/i });
    expect(nav).toBeInTheDocument();

    const dashboardLink = screen.getByRole("link", { name: "Dashboard" });
    expect(dashboardLink).toHaveAttribute("aria-current", "page");

    const menuButton = screen.getByRole("button", { name: /Open navigation menu/i });
    expect(menuButton).toHaveAttribute("aria-expanded", "false");
    await user.click(menuButton);
    expect(
      screen.getByRole("navigation", { name: /Mobile navigation/i }),
    ).toBeInTheDocument();
  });
});
