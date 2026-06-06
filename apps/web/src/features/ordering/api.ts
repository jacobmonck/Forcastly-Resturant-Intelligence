import { apiFetch } from "@/lib/api/client";
import type {
  OrderRecommendation,
  OrderRecommendationCreateInput,
  Paginated,
  SupplierOrder,
  UUID,
} from "@/types/api";

export const orderingApi = {
  listRecommendations: (
    businessId: UUID,
    params: { status?: string; location_id?: UUID; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<OrderRecommendation>>(
      `/businesses/${businessId}/order-recommendations`,
      { query: params },
    ),
  getRecommendation: (businessId: UUID, recommendationId: UUID) =>
    apiFetch<OrderRecommendation>(
      `/businesses/${businessId}/order-recommendations/${recommendationId}`,
    ),
  createRecommendation: (businessId: UUID, payload: OrderRecommendationCreateInput) =>
    apiFetch<OrderRecommendation>(`/businesses/${businessId}/order-recommendations`, {
      method: "POST",
      body: payload,
    }),

  listSupplierOrders: (
    businessId: UUID,
    params: {
      status?: string;
      supplier_id?: UUID;
      location_id?: UUID;
      page?: number;
      page_size?: number;
    } = {},
  ) =>
    apiFetch<Paginated<SupplierOrder>>(`/businesses/${businessId}/supplier-orders`, {
      query: params,
    }),
  getSupplierOrder: (businessId: UUID, supplierOrderId: UUID) =>
    apiFetch<SupplierOrder>(`/businesses/${businessId}/supplier-orders/${supplierOrderId}`),
  approveSupplierOrder: (businessId: UUID, supplierOrderId: UUID) =>
    apiFetch<SupplierOrder>(
      `/businesses/${businessId}/supplier-orders/${supplierOrderId}/approve`,
      { method: "POST" },
    ),
  sendSupplierOrderEmail: (businessId: UUID, supplierOrderId: UUID) =>
    apiFetch<{ message_id: string; status: string }>(
      `/businesses/${businessId}/supplier-orders/${supplierOrderId}/send-email`,
      { method: "POST" },
    ),
};
