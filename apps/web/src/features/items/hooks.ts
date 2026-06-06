"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { ItemCreateInput, ItemUpdateInput, UUID } from "@/types/api";

import { itemsApi } from "./api";

export function useItems(
  businessId: UUID | null,
  params: { page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.items(businessId, params) : ["items", "none"],
    queryFn: () => itemsApi.list(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useCreateItem(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ItemCreateInput) => itemsApi.create(businessId, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["businesses", businessId, "items"] }),
  });
}

export function useUpdateItem(businessId: UUID, itemId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ItemUpdateInput) => itemsApi.update(businessId, itemId, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["businesses", businessId, "items"] }),
  });
}
