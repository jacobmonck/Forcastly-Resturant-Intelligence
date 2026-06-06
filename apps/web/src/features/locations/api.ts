import { apiFetch } from "@/lib/api/client";
import type {
  Location,
  LocationCreateInput,
  LocationUpdateInput,
  Paginated,
  UUID,
} from "@/types/api";

export const locationsApi = {
  list: (businessId: UUID, params: { page?: number; page_size?: number } = {}) =>
    apiFetch<Paginated<Location>>(`/businesses/${businessId}/locations`, { query: params }),
  create: (businessId: UUID, payload: LocationCreateInput) =>
    apiFetch<Location>(`/businesses/${businessId}/locations`, {
      method: "POST",
      body: payload,
    }),
  update: (businessId: UUID, locationId: UUID, payload: LocationUpdateInput) =>
    apiFetch<Location>(`/businesses/${businessId}/locations/${locationId}`, {
      method: "PATCH",
      body: payload,
    }),
};
