"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type {
  Business,
  BusinessCreateInput,
  BusinessUpdateInput,
  UUID,
} from "@/types/api";

import { businessesApi } from "./api";

export function useMe() {
  return useQuery({
    queryKey: queryKeys.me(),
    queryFn: () => businessesApi.me(),
    staleTime: STALE_TIME.static,
  });
}

export function useBusinessesList(params: { page?: number; page_size?: number } = {}) {
  return useQuery({
    queryKey: ["businesses", "list", params],
    queryFn: () => businessesApi.list(params),
    staleTime: STALE_TIME.static,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useBusiness(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId ? queryKeys.business(businessId) : ["businesses", "none"],
    queryFn: () => businessesApi.get(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
  });
}

export function useCreateBusiness() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: BusinessCreateInput) => businessesApi.create(payload),
    onSuccess: (created: Business) => {
      qc.invalidateQueries({ queryKey: queryKeys.businesses() });
      qc.setQueryData(queryKeys.business(created.id), created);
    },
  });
}

export function useUpdateBusiness(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: BusinessUpdateInput) => businessesApi.update(businessId, payload),
    onSuccess: (updated: Business) => {
      qc.setQueryData(queryKeys.business(businessId), updated);
      qc.invalidateQueries({ queryKey: queryKeys.businesses() });
    },
  });
}
