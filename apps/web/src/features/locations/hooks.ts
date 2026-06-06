"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { LocationCreateInput, LocationUpdateInput, UUID } from "@/types/api";

import { locationsApi } from "./api";

export function useLocations(
  businessId: UUID | null,
  params: { page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.locations(businessId, params)
      : ["locations", "none"],
    queryFn: () => locationsApi.list(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useCreateLocation(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: LocationCreateInput) => locationsApi.create(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "locations"] });
    },
  });
}

export function useUpdateLocation(businessId: UUID, locationId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: LocationUpdateInput) =>
      locationsApi.update(businessId, locationId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "locations"] });
    },
  });
}
