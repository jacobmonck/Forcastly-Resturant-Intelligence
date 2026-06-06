import { apiFetch } from "@/lib/api/client";
import type {
  Item,
  ItemCreateInput,
  ItemUpdateInput,
  Paginated,
  UUID,
} from "@/types/api";

export const itemsApi = {
  list: (businessId: UUID, params: { page?: number; page_size?: number } = {}) =>
    apiFetch<Paginated<Item>>(`/businesses/${businessId}/items`, { query: params }),
  create: (businessId: UUID, payload: ItemCreateInput) =>
    apiFetch<Item>(`/businesses/${businessId}/items`, { method: "POST", body: payload }),
  update: (businessId: UUID, itemId: UUID, payload: ItemUpdateInput) =>
    apiFetch<Item>(`/businesses/${businessId}/items/${itemId}`, {
      method: "PATCH",
      body: payload,
    }),
};
