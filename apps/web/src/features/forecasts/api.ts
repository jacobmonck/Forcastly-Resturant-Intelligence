import { apiFetch, rawApiFetch } from "@/lib/api/client";
import type {
  ForecastJob,
  ForecastJobCreateInput,
  ForecastResult,
  Paginated,
  UUID,
} from "@/types/api";

export const forecastsApi = {
  listJobs: (
    businessId: UUID,
    params: { status?: string; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<ForecastJob>>(`/businesses/${businessId}/forecast-jobs`, {
      query: params,
    }),
  createJob: (businessId: UUID, payload: ForecastJobCreateInput) =>
    apiFetch<ForecastJob>(`/businesses/${businessId}/forecast-jobs`, {
      method: "POST",
      body: payload,
    }),
  getJob: (businessId: UUID, jobId: UUID) =>
    apiFetch<ForecastJob>(`/businesses/${businessId}/forecast-jobs/${jobId}`),
  getResults: (
    businessId: UUID,
    jobId: UUID,
    params: { page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<ForecastResult>>(
      `/businesses/${businessId}/forecast-jobs/${jobId}/results`,
      { query: params },
    ),
  exportResultsCsvUrl: (businessId: UUID, jobId: UUID) =>
    `/businesses/${businessId}/forecast-jobs/${jobId}/results.csv`,
  downloadResultsCsv: async (businessId: UUID, jobId: UUID) => {
    const res = await rawApiFetch(
      `/businesses/${businessId}/forecast-jobs/${jobId}/results.csv`,
    );
    return res.blob();
  },
};
