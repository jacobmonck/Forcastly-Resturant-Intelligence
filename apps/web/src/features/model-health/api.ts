import { apiFetch } from "@/lib/api/client";

export type ModelHealthStatus =
  | "healthy"
  | "cold_start"
  | "retraining_queued"
  | "falling_back_to_baseline"
  | "retraining_failed"
  | "no_live_data";

export interface ModelHealth {
  business_id: string;
  status: ModelHealthStatus;
  model_id: string | null;
  bundle_schema_version: number | null;
  training_start_date: string | null;
  training_end_date: string | null;
  trained_at: string | null;
  live_wape: number | null;
  baseline_wape: number | null;
}

export async function fetchModelHealth(businessId: string): Promise<ModelHealth> {
  return apiFetch<ModelHealth>(
    `/businesses/${encodeURIComponent(businessId)}/forecasting/model-health`,
  );
}
