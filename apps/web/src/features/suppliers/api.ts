import { apiFetch } from "@/lib/api/client";
import type {
  Paginated,
  Supplier,
  SupplierInput,
  SupplierItem,
  SupplierItemInput,
  SupplierItemUpdateInput,
  SupplierUpdateInput,
  UUID,
} from "@/types/api";

export const suppliersApi = {
  list: (businessId: UUID, params: { page?: number; page_size?: number } = {}) =>
    apiFetch<Paginated<Supplier>>(`/businesses/${businessId}/suppliers`, { query: params }),
  get: (businessId: UUID, supplierId: UUID) =>
    apiFetch<Supplier>(`/businesses/${businessId}/suppliers/${supplierId}`),
  create: (businessId: UUID, payload: SupplierInput) =>
    apiFetch<Supplier>(`/businesses/${businessId}/suppliers`, {
      method: "POST",
      body: payload,
    }),
  update: (businessId: UUID, supplierId: UUID, payload: SupplierUpdateInput) =>
    apiFetch<Supplier>(`/businesses/${businessId}/suppliers/${supplierId}`, {
      method: "PATCH",
      body: payload,
    }),
  listItems: (
    businessId: UUID,
    supplierId: UUID,
    params: { page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<SupplierItem>>(
      `/businesses/${businessId}/suppliers/${supplierId}/items`,
      { query: params },
    ),
  addItem: (businessId: UUID, supplierId: UUID, payload: SupplierItemInput) =>
    apiFetch<SupplierItem>(`/businesses/${businessId}/suppliers/${supplierId}/items`, {
      method: "POST",
      body: payload,
    }),
  updateItem: (businessId: UUID, supplierItemId: UUID, payload: SupplierItemUpdateInput) =>
    apiFetch<SupplierItem>(`/businesses/${businessId}/supplier-items/${supplierItemId}`, {
      method: "PATCH",
      body: payload,
    }),
};
