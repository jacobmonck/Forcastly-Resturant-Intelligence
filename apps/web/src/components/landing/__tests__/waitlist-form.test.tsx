import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";

import { WaitlistForm } from "../waitlist-form";

vi.mock("@/lib/api/client", () => ({
  apiFetch: vi.fn(),
}));

import { apiFetch } from "@/lib/api/client";

function renderForm(props: { source: "hero" | "final_cta" }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <WaitlistForm source={props.source} />
    </QueryClientProvider>,
  );
}

describe("WaitlistForm", () => {
  beforeEach(() => {
    vi.mocked(apiFetch).mockReset();
  });

  it("submits the email and shows the success state", async () => {
    vi.mocked(apiFetch).mockResolvedValue({ status: "joined" });
    const user = userEvent.setup();
    renderForm({ source: "hero" });

    await user.type(screen.getByLabelText(/email/i), "ada@example.com");
    await user.click(screen.getByRole("button", { name: /join waitlist/i }));

    await waitFor(() =>
      expect(screen.getByText(/you're on the list/i)).toBeInTheDocument(),
    );
    expect(apiFetch).toHaveBeenCalledWith("/waitlist", {
      method: "POST",
      body: expect.objectContaining({
        email: "ada@example.com",
        source: "hero",
      }),
    });
  });

  it("shows an inline validation error on bad email", async () => {
    const user = userEvent.setup();
    renderForm({ source: "hero" });

    await user.type(screen.getByLabelText(/email/i), "not-an-email");
    await user.click(screen.getByRole("button", { name: /join waitlist/i }));

    expect(await screen.findByText(/enter a valid email/i)).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("includes the honeypot field but doesn't expose it to keyboard users", () => {
    renderForm({ source: "hero" });
    const honeypot = document.querySelector<HTMLInputElement>(
      'input[name="company_phone"]',
    );
    expect(honeypot).not.toBeNull();
    expect(honeypot!.tabIndex).toBe(-1);
    expect(honeypot!.getAttribute("aria-hidden")).toBe("true");
  });
});
