import { apiFetch } from "@/lib/api/client";
import type {
  InventorySnapshot,
  InventorySnapshotInput,
  Paginated,
  UUID,
} from "@/types/api";

export const inventoryApi = {
  list: (
    businessId: UUID,
    params: { location_id?: UUID; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<InventorySnapshot>>(`/businesses/${businessId}/inventory`, {
      query: params,
    }),
  create: (businessId: UUID, payload: InventorySnapshotInput) =>
    apiFetch<InventorySnapshot>(`/businesses/${businessId}/inventory-snapshots`, {
      method: "POST",
      body: payload,
    }),
};
