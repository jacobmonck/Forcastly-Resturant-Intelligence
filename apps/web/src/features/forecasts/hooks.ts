"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { ForecastJobCreateInput, UUID } from "@/types/api";

import { forecastsApi } from "./api";

export function useForecastJobs(
  businessId: UUID | null,
  params: { status?: string; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.forecastJobs(businessId, params)
      : ["forecast-jobs", "none"],
    queryFn: () => forecastsApi.listJobs(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.short,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
    refetchInterval: (q) => {
      // Light-touch poll while any visible job is still running.
      const data = q.state.data;
      if (!data) return false;
      const anyActive = data.items.some(
        (j) => j.status === "queued" || j.status === "running",
      );
      return anyActive ? 5_000 : false;
    },
  });
}

export function useForecastJob(businessId: UUID | null, jobId: UUID | null) {
  return useQuery({
    queryKey:
      businessId && jobId
        ? queryKeys.forecastJob(businessId, jobId)
        : ["forecast-jobs", "none"],
    queryFn: () => forecastsApi.getJob(businessId!, jobId!),
    enabled: !!businessId && !!jobId,
    refetchInterval: (q) => {
      const data = q.state.data;
      if (!data) return 2_000;
      if (data.status === "queued" || data.status === "running") return 2_000;
      return false;
    },
  });
}

export function useForecastResults(
  businessId: UUID | null,
  jobId: UUID | null,
  params: { page?: number; page_size?: number } = {},
  options: { enabled?: boolean } = {},
) {
  return useQuery({
    queryKey:
      businessId && jobId
        ? queryKeys.forecastResults(businessId, jobId, params)
        : ["forecast-results", "none"],
    queryFn: () => forecastsApi.getResults(businessId!, jobId!, params),
    enabled: !!businessId && !!jobId && (options.enabled ?? true),
    // Completed forecasts never change; safe to cache aggressively.
    staleTime: STALE_TIME.static,
    placeholderData: keepPreviousData,
  });
}

export function useCreateForecastJob(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ForecastJobCreateInput) =>
      forecastsApi.createJob(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "forecast-jobs"],
      });
      qc.invalidateQueries({ queryKey: queryKeys.dashboardSummary(businessId) });
    },
  });
}
