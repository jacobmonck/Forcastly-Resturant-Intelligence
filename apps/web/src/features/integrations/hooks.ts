"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { UUID } from "@/types/api";

import { integrationsApi } from "./api";

export function usePosConnections(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.posConnections(businessId)
      : ["pos-connections", "none"],
    queryFn: () => integrationsApi.listPosConnections(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
  });
}

export function usePosSyncRuns(
  businessId: UUID | null,
  params: { connection_id?: UUID; status?: string; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.posSyncRuns(businessId, params) : ["pos-runs", "none"],
    queryFn: () => integrationsApi.listPosSyncRuns(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.short,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useEmailStatus(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId ? queryKeys.emailStatus(businessId) : ["email", "none"],
    queryFn: () => integrationsApi.emailStatus(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.static,
  });
}

export function useEmailMessages(
  businessId: UUID | null,
  params: { status?: string; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.emailMessages(businessId, params)
      : ["email-messages", "none"],
    queryFn: () => integrationsApi.listEmailMessages(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.medium,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useConnectSquare(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (accessToken: string) => integrationsApi.connectSquare(businessId, accessToken),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: queryKeys.posConnections(businessId) }),
  });
}

export function useTriggerSquareSync(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ connectionId, syncType }: { connectionId: UUID; syncType: string }) =>
      integrationsApi.triggerSquareSync(businessId, connectionId, syncType),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.posConnections(businessId) });
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "pos", "sync-runs"] });
    },
  });
}
