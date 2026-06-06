import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";

import { useDashboardSummary } from "./hooks";

function makeWrapper(client: QueryClient) {
  // eslint-disable-next-line react/display-name
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
}

describe("useDashboardSummary", () => {
  beforeEach(() => {
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          business_id: "biz-1",
          generated_at: new Date().toISOString(),
          latest_forecast: null,
          forecast_job_counts: { queued: 0, running: 0, completed: 0, failed: 0 },
          upcoming_demand: [],
          top_high_demand_items: [],
          stockout_risk_count: 3,
          waste_risk_count: 1,
          pending_supplier_orders: [],
          pending_supplier_order_count: 2,
          unread_notification_count: 0,
          recent_notifications: [],
          integrations: {
            pos_connected: true,
            pos_last_sync_at: null,
            pos_recent_failures: 0,
            weather_provider: "open_meteo",
            weather_locations_with_coverage: 1,
            weather_locations_missing_coordinates: 0,
            email_provider: "fake",
            email_configured: true,
            email_recent_failures: 0,
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns parsed dashboard summary data", async () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { result } = renderHook(() => useDashboardSummary("biz-1"), {
      wrapper: makeWrapper(client),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.stockout_risk_count).toBe(3);
    expect(result.current.data?.pending_supplier_order_count).toBe(2);
  });

  it("is disabled when no business is active", () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { result } = renderHook(() => useDashboardSummary(null), {
      wrapper: makeWrapper(client),
    });
    expect(result.current.fetchStatus).toBe("idle");
  });
});
