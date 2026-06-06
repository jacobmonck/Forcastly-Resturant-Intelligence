import { apiFetch } from "@/lib/api/client";
import type {
  Business,
  BusinessCreateInput,
  BusinessUpdateInput,
  Me,
  Paginated,
  UUID,
} from "@/types/api";

export const businessesApi = {
  list: (params: { page?: number; page_size?: number } = {}) =>
    apiFetch<Paginated<Business>>("/businesses", { query: params }),
  create: (payload: BusinessCreateInput) =>
    apiFetch<Business>("/businesses", { method: "POST", body: payload }),
  get: (businessId: UUID) => apiFetch<Business>(`/businesses/${businessId}`),
  update: (businessId: UUID, payload: BusinessUpdateInput) =>
    apiFetch<Business>(`/businesses/${businessId}`, {
      method: "PATCH",
      body: payload,
    }),
  me: () => apiFetch<Me>("/me"),
};
