"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { OrderRecommendationCreateInput, UUID } from "@/types/api";

import { orderingApi } from "./api";

export function useOrderRecommendations(
  businessId: UUID | null,
  params: { status?: string; location_id?: UUID; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.orderRecommendations(businessId, params)
      : ["order-recommendations", "none"],
    queryFn: () => orderingApi.listRecommendations(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.medium,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useOrderRecommendation(businessId: UUID | null, recommendationId: UUID | null) {
  return useQuery({
    queryKey:
      businessId && recommendationId
        ? queryKeys.orderRecommendation(businessId, recommendationId)
        : ["order-recommendations", "none"],
    queryFn: () => orderingApi.getRecommendation(businessId!, recommendationId!),
    enabled: !!businessId && !!recommendationId,
    staleTime: STALE_TIME.medium,
  });
}

export function useSupplierOrders(
  businessId: UUID | null,
  params: {
    status?: string;
    supplier_id?: UUID;
    location_id?: UUID;
    page?: number;
    page_size?: number;
  } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.supplierOrders(businessId, params)
      : ["supplier-orders", "none"],
    queryFn: () => orderingApi.listSupplierOrders(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.medium,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useCreateOrderRecommendation(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: OrderRecommendationCreateInput) =>
      orderingApi.createRecommendation(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "order-recommendations"],
      });
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "supplier-orders"],
      });
      qc.invalidateQueries({ queryKey: queryKeys.dashboardSummary(businessId) });
    },
  });
}

export function useApproveSupplierOrder(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (supplierOrderId: UUID) =>
      orderingApi.approveSupplierOrder(businessId, supplierOrderId),
    onSuccess: () => {
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "supplier-orders"],
      });
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "order-recommendations"],
      });
      qc.invalidateQueries({ queryKey: queryKeys.dashboardSummary(businessId) });
    },
  });
}

export function useSendSupplierOrderEmail(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (supplierOrderId: UUID) =>
      orderingApi.sendSupplierOrderEmail(businessId, supplierOrderId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "supplier-orders"] });
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "email", "messages"] });
    },
  });
}
