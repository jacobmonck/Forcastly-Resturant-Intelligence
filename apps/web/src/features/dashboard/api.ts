import { apiFetch } from "@/lib/api/client";
import type { DashboardSummary, UUID } from "@/types/api";

export const dashboardApi = {
  summary: (businessId: UUID) =>
    apiFetch<DashboardSummary>(`/businesses/${businessId}/dashboard/summary`),
};
