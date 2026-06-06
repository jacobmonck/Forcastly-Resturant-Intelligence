import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MarketingNav } from "../marketing-nav";

vi.mock("@/lib/auth/use-auth", () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from "@/lib/auth/use-auth";

function withProviders(node: React.ReactNode) {
  const client = new QueryClient();
  return <QueryClientProvider client={client}>{node}</QueryClientProvider>;
}

describe("MarketingNav", () => {
  it("renders 'Sign in' and 'Join waitlist' for logged-out visitors", () => {
    vi.mocked(useAuth).mockReturnValue({
      session: null,
      loading: false,
    } as ReturnType<typeof useAuth>);

    render(withProviders(<MarketingNav />));

    expect(screen.getByRole("link", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /join waitlist/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /go to app/i })).not.toBeInTheDocument();
  });

  it("renders 'Go to app' once a session is resolved", () => {
    vi.mocked(useAuth).mockReturnValue({
      session: { userId: "u1", email: "x@y.com" },
      loading: false,
    } as unknown as ReturnType<typeof useAuth>);

    render(withProviders(<MarketingNav />));

    expect(screen.getByRole("link", { name: /go to app/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /sign in/i })).not.toBeInTheDocument();
  });

  it("during initial loading shows the logged-out shell (no flash)", () => {
    vi.mocked(useAuth).mockReturnValue({
      session: null,
      loading: true,
    } as ReturnType<typeof useAuth>);

    render(withProviders(<MarketingNav />));

    // During load, we render the logged-out CTA. Once auth resolves to a
    // session, the second render swaps to 'Go to app'. We intentionally
    // never render 'Go to app' speculatively.
    expect(screen.getByRole("link", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /go to app/i })).not.toBeInTheDocument();
  });
});
