import { apiFetch } from "@/lib/api/client";
import type {
  BacktestJob,
  BacktestJobCreateInput,
  BacktestMetric,
  BacktestResult,
  Paginated,
  UUID,
} from "@/types/api";

export const backtestsApi = {
  listJobs: (
    businessId: UUID,
    params: { status?: string; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<BacktestJob>>(`/businesses/${businessId}/backtest-jobs`, {
      query: params,
    }),
  createJob: (businessId: UUID, payload: BacktestJobCreateInput) =>
    apiFetch<BacktestJob>(`/businesses/${businessId}/backtest-jobs`, {
      method: "POST",
      body: payload,
    }),
  getJob: (businessId: UUID, jobId: UUID) =>
    apiFetch<BacktestJob>(`/businesses/${businessId}/backtest-jobs/${jobId}`),
  getResults: (
    businessId: UUID,
    jobId: UUID,
    params: { page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<BacktestResult>>(
      `/businesses/${businessId}/backtest-jobs/${jobId}/results`,
      { query: params },
    ),
  getMetrics: (businessId: UUID, jobId: UUID) =>
    apiFetch<BacktestMetric[]>(`/businesses/${businessId}/backtest-jobs/${jobId}/metrics`),
};
