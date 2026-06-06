"use client";

import { useQuery } from "@tanstack/react-query";

import { STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { UUID } from "@/types/api";

import { dashboardApi } from "./api";

export function useDashboardSummary(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.dashboardSummary(businessId)
      : ["dashboard", "none"],
    queryFn: () => dashboardApi.summary(businessId!),
    enabled: !!businessId,
    // Short stale window so navigating back shows fresh-enough data
    // without a network round-trip, but the background poll still keeps
    // it current.
    staleTime: STALE_TIME.short,
    refetchInterval: 60_000,
  });
}
