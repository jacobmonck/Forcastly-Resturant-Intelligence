"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { UUID } from "@/types/api";

import { weatherApi } from "./api";

export function useWeatherStatus(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId ? queryKeys.weatherStatus(businessId) : ["weather", "none"],
    queryFn: () => weatherApi.status(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
  });
}

export function useWeatherCovariates(
  businessId: UUID | null,
  params: { location_id?: UUID; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.covariates(businessId, params) : ["covariates", "none"],
    queryFn: () => weatherApi.listCovariates(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useSyncWeatherHistory(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { location_id: UUID; start_date: string; end_date: string }) =>
      weatherApi.syncHistory(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.weatherStatus(businessId) });
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "covariates"] });
    },
  });
}

export function useSyncWeatherForecast(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { location_id: UUID; days_ahead: number }) =>
      weatherApi.syncForecast(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.weatherStatus(businessId) });
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "covariates"] });
    },
  });
}
