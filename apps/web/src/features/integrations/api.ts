import { apiFetch } from "@/lib/api/client";
import type {
  EmailMessage,
  EmailStatus,
  Paginated,
  POSConnection,
  POSSyncRun,
  UUID,
} from "@/types/api";

export const integrationsApi = {
  listPosConnections: (
    businessId: UUID,
    params: { page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<POSConnection>>(`/businesses/${businessId}/pos/connections`, {
      query: params,
    }),
  connectSquare: (businessId: UUID, accessToken: string) =>
    apiFetch<POSConnection>(`/businesses/${businessId}/pos/square/connect`, {
      method: "POST",
      body: { access_token: accessToken },
    }),
  triggerSquareSync: (businessId: UUID, connectionId: UUID, syncType: string) =>
    apiFetch<{
      sync_run_id: string;
      status: string;
      records_fetched: number;
      error_message: string | null;
    }>(`/businesses/${businessId}/pos/square/sync`, {
      method: "POST",
      body: { connection_id: connectionId, sync_type: syncType },
    }),
  listPosSyncRuns: (
    businessId: UUID,
    params: {
      connection_id?: UUID;
      status?: string;
      page?: number;
      page_size?: number;
    } = {},
  ) =>
    apiFetch<Paginated<POSSyncRun>>(`/businesses/${businessId}/pos/sync-runs`, {
      query: params,
    }),

  emailStatus: (businessId: UUID) =>
    apiFetch<EmailStatus>(`/businesses/${businessId}/email/status`),
  listEmailMessages: (
    businessId: UUID,
    params: { status?: string; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<EmailMessage>>(`/businesses/${businessId}/email/messages`, {
      query: params,
    }),
};
