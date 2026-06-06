"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { InventorySnapshotInput, UUID } from "@/types/api";

import { inventoryApi } from "./api";

export function useInventory(
  businessId: UUID | null,
  params: { location_id?: UUID; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.inventory(businessId, params) : ["inventory", "none"],
    queryFn: () => inventoryApi.list(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.medium,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useCreateInventorySnapshot(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: InventorySnapshotInput) => inventoryApi.create(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "inventory"] });
    },
  });
}
