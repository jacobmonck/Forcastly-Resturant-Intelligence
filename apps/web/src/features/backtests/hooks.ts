"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { BacktestJobCreateInput, UUID } from "@/types/api";

import { backtestsApi } from "./api";

export function useBacktestJobs(
  businessId: UUID | null,
  params: { status?: string; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.backtestJobs(businessId, params)
      : ["backtest-jobs", "none"],
    queryFn: () => backtestsApi.listJobs(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.short,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
    refetchInterval: (q) => {
      const data = q.state.data;
      if (!data) return false;
      const anyActive = data.items.some(
        (j) => j.status === "queued" || j.status === "running",
      );
      return anyActive ? 5_000 : false;
    },
  });
}

export function useBacktestJob(businessId: UUID | null, jobId: UUID | null) {
  return useQuery({
    queryKey:
      businessId && jobId
        ? queryKeys.backtestJob(businessId, jobId)
        : ["backtest-jobs", "none"],
    queryFn: () => backtestsApi.getJob(businessId!, jobId!),
    enabled: !!businessId && !!jobId,
    refetchInterval: (q) => {
      const data = q.state.data;
      if (!data) return 2_000;
      if (data.status === "queued" || data.status === "running") return 2_000;
      return false;
    },
  });
}

export function useBacktestResults(
  businessId: UUID | null,
  jobId: UUID | null,
  params: { page?: number; page_size?: number } = {},
  options: { enabled?: boolean } = {},
) {
  return useQuery({
    queryKey:
      businessId && jobId
        ? queryKeys.backtestResults(businessId, jobId, params)
        : ["backtest-results", "none"],
    queryFn: () => backtestsApi.getResults(businessId!, jobId!, params),
    enabled: !!businessId && !!jobId && (options.enabled ?? true),
    // Completed backtests never change; safe to cache aggressively.
    staleTime: STALE_TIME.static,
    placeholderData: keepPreviousData,
  });
}

export function useBacktestMetrics(
  businessId: UUID | null,
  jobId: UUID | null,
  options: { enabled?: boolean } = {},
) {
  return useQuery({
    queryKey:
      businessId && jobId
        ? queryKeys.backtestMetrics(businessId, jobId)
        : ["backtest-metrics", "none"],
    queryFn: () => backtestsApi.getMetrics(businessId!, jobId!),
    enabled: !!businessId && !!jobId && (options.enabled ?? true),
    staleTime: STALE_TIME.static,
  });
}

export function useCreateBacktestJob(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: BacktestJobCreateInput) =>
      backtestsApi.createJob(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "backtest-jobs"],
      });
    },
  });
}
