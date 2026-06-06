import { apiFetch } from "@/lib/api/client";
import type { CovariateInput, SalesObservationInput, UUID } from "@/types/api";

export interface BulkUpsertResponse {
  created: number;
  updated: number;
  errors?: string[];
}

export const salesApi = {
  bulkUpsertSales: (businessId: UUID, observations: SalesObservationInput[]) =>
    apiFetch<BulkUpsertResponse>(`/businesses/${businessId}/sales-observations:bulk-upsert`, {
      method: "POST",
      body: { observations },
    }),
  bulkUpsertCovariates: (businessId: UUID, observations: CovariateInput[]) =>
    apiFetch<BulkUpsertResponse>(`/businesses/${businessId}/covariates:bulk-upsert`, {
      method: "POST",
      body: { observations },
    }),
};
