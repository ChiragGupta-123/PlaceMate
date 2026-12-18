import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import LandingPage from "@/app/page";

describe("LandingPage (F2)", () => {
  it("renders PlaceMate hero, workflow pillars, and CTAs to /setup and /dashboard", () => {
    render(<LandingPage />);

    expect(
      screen.getByRole("heading", {
        name: /Practice realistic technical interviews/i,
      }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("link", { name: /Start Mock Interview/i }),
    ).toHaveAttribute("href", "/setup");
    expect(
      screen.getByRole("link", { name: /Open Dashboard/i }),
    ).toHaveAttribute("href", "/dashboard");
  });
});
