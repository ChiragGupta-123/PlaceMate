import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SubmitConfirmDialog } from "@/components/features/workspace/SubmitConfirmDialog";

describe("SubmitConfirmDialog (G2 confirmation)", () => {
  it("displays attempt X of 4 and triggers onConfirm only after confirmation", async () => {
    const onConfirm = vi.fn();
    const onOpenChange = vi.fn();
    const user = userEvent.setup();

    render(
      <SubmitConfirmDialog
        open={true}
        onOpenChange={onOpenChange}
        executionAttempts={1}
        language="python"
        isSubmitting={false}
        onConfirm={onConfirm}
      />,
    );

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("attempt 2 of 4");

    await user.click(screen.getByRole("button", { name: /Confirm Submit \(2\/4\)/i }));
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
