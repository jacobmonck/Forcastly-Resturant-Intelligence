import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { FAQ } from "../faq";

describe("FAQ", () => {
  it("renders all questions collapsed by default", () => {
    render(<FAQ />);
    const buttons = screen.getAllByRole("button", { expanded: false });
    expect(buttons.length).toBeGreaterThanOrEqual(5);
  });

  it("expands an item on click and keeps it independent of the others", async () => {
    const user = userEvent.setup();
    render(<FAQ />);
    const first = screen.getAllByRole("button")[0];
    const second = screen.getAllByRole("button")[1];

    await user.click(first);
    expect(first).toHaveAttribute("aria-expanded", "true");
    expect(second).toHaveAttribute("aria-expanded", "false");

    await user.click(second);
    // Independent — opening the second one does NOT close the first.
    expect(first).toHaveAttribute("aria-expanded", "true");
    expect(second).toHaveAttribute("aria-expanded", "true");
  });
});
