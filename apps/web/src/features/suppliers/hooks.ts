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
  SupplierInput,
  SupplierItemInput,
  SupplierItemUpdateInput,
  SupplierUpdateInput,
  UUID,
} from "@/types/api";

import { suppliersApi } from "./api";

export function useSuppliers(
  businessId: UUID | null,
  params: { page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.suppliers(businessId, params) : ["suppliers", "none"],
    queryFn: () => suppliersApi.list(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useSupplier(businessId: UUID | null, supplierId: UUID | null) {
  return useQuery({
    queryKey:
      businessId && supplierId
        ? queryKeys.supplier(businessId, supplierId)
        : ["suppliers", "none"],
    queryFn: () => suppliersApi.get(businessId!, supplierId!),
    enabled: !!businessId && !!supplierId,
    staleTime: STALE_TIME.long,
  });
}

export function useSupplierItems(
  businessId: UUID | null,
  supplierId: UUID | null,
  params: { page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey:
      businessId && supplierId
        ? queryKeys.supplierItems(businessId, supplierId, params)
        : ["supplier-items", "none"],
    queryFn: () => suppliersApi.listItems(businessId!, supplierId!, params),
    enabled: !!businessId && !!supplierId,
    staleTime: STALE_TIME.long,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useCreateSupplier(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: SupplierInput) => suppliersApi.create(businessId, payload),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "suppliers"] }),
  });
}

export function useUpdateSupplier(businessId: UUID, supplierId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: SupplierUpdateInput) =>
      suppliersApi.update(businessId, supplierId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "suppliers"] });
      qc.invalidateQueries({ queryKey: queryKeys.supplier(businessId, supplierId) });
    },
  });
}

export function useAddSupplierItem(businessId: UUID, supplierId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: SupplierItemInput) =>
      suppliersApi.addItem(businessId, supplierId, payload),
    onSuccess: () =>
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "suppliers", supplierId, "items"],
      }),
  });
}

export function useUpdateSupplierItem(businessId: UUID, supplierItemId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: SupplierItemUpdateInput) =>
      suppliersApi.updateItem(businessId, supplierItemId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "suppliers"] });
    },
  });
}
