import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";

import { BusinessSwitcher } from "./business-switcher";
import { useActiveBusinessStore } from "@/lib/active-business";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

const sampleBusinesses = [
  { id: "biz-1", name: "Acme Burgers", slug: "acme", timezone: "UTC" },
  { id: "biz-2", name: "Diner Co", slug: "diner", timezone: "UTC" },
];

describe("BusinessSwitcher", () => {
  beforeEach(() => {
    useActiveBusinessStore.setState({ activeBusinessId: null });
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          items: sampleBusinesses,
          total: sampleBusinesses.length,
          page: 1,
          page_size: 100,
          pages: 1,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
  });
  afterEach(() => vi.restoreAllMocks());

  it("auto-selects the first business when none is active", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <BusinessSwitcher />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(useActiveBusinessStore.getState().activeBusinessId).toBe("biz-1");
    });
    expect(screen.getByText("Acme Burgers")).toBeInTheDocument();
  });
});
