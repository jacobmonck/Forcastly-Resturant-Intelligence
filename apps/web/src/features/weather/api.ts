import { apiFetch } from "@/lib/api/client";
import type { CovariateObservation, Paginated, UUID, WeatherStatus } from "@/types/api";

export interface WeatherSyncResponse {
  upserted: number;
}

export const weatherApi = {
  status: (businessId: UUID) =>
    apiFetch<WeatherStatus>(`/businesses/${businessId}/weather/status`),
  syncHistory: (
    businessId: UUID,
    payload: { location_id: UUID; start_date: string; end_date: string },
  ) =>
    apiFetch<WeatherSyncResponse>(`/businesses/${businessId}/weather/sync-history`, {
      method: "POST",
      body: payload,
    }),
  syncForecast: (businessId: UUID, payload: { location_id: UUID; days_ahead: number }) =>
    apiFetch<WeatherSyncResponse>(`/businesses/${businessId}/weather/sync-forecast`, {
      method: "POST",
      body: payload,
    }),
  generateCalendar: (
    businessId: UUID,
    payload: {
      location_id: UUID;
      start_date: string;
      end_date: string;
      country_code?: string;
      subdivision?: string | null;
    },
  ) =>
    apiFetch<WeatherSyncResponse>(`/businesses/${businessId}/calendar/generate`, {
      method: "POST",
      body: payload,
    }),
  listCovariates: (
    businessId: UUID,
    params: { location_id?: UUID; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<CovariateObservation>>(`/businesses/${businessId}/covariates`, {
      query: params,
    }),
};
