"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type { Notification, Paginated, UUID } from "@/types/api";

import { notificationsApi } from "./api";

export function useNotifications(
  businessId: UUID | null,
  params: { unread_only?: boolean; page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.notifications(businessId, params)
      : ["notifications", "none"],
    queryFn: () => notificationsApi.list(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.short,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useUnreadNotificationCount(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId
      ? queryKeys.notificationUnreadCount(businessId)
      : ["notifications", "unread", "none"],
    queryFn: () => notificationsApi.unreadCount(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.short,
    refetchInterval: 30_000,
  });
}

export function useMarkNotificationRead(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (notificationId: UUID) =>
      notificationsApi.markRead(businessId, notificationId),
    // Optimistic update — flip the row to read immediately, roll back if
    // the server rejects. Same logic for any list query keyed under
    // ``["businesses", businessId, "notifications", …]``.
    onMutate: async (notificationId: UUID) => {
      const listKey = ["businesses", businessId, "notifications"] as const;
      await qc.cancelQueries({ queryKey: listKey });
      const snapshots = qc.getQueriesData<Paginated<Notification>>({ queryKey: listKey });
      for (const [key, value] of snapshots) {
        if (!value) continue;
        qc.setQueryData(key, {
          ...value,
          items: value.items.map((n) =>
            n.id === notificationId
              ? { ...n, is_read: true, read_at: new Date().toISOString() }
              : n,
          ),
        });
      }
      // Bump the unread count down by 1 so the top-bar badge moves now.
      qc.setQueryData<{ unread: number }>(
        queryKeys.notificationUnreadCount(businessId),
        (prev) => (prev ? { unread: Math.max(0, prev.unread - 1) } : prev),
      );
      return { snapshots };
    },
    onError: (_err, _id, ctx) => {
      // Restore on failure so the UI doesn't lie.
      for (const [key, value] of ctx?.snapshots ?? []) qc.setQueryData(key, value);
      qc.invalidateQueries({ queryKey: queryKeys.notificationUnreadCount(businessId) });
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "notifications"] });
    },
  });
}

export function useMarkAllNotificationsRead(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => notificationsApi.markAllRead(businessId),
    onMutate: async () => {
      const listKey = ["businesses", businessId, "notifications"] as const;
      await qc.cancelQueries({ queryKey: listKey });
      const snapshots = qc.getQueriesData<Paginated<Notification>>({ queryKey: listKey });
      const now = new Date().toISOString();
      for (const [key, value] of snapshots) {
        if (!value) continue;
        qc.setQueryData(key, {
          ...value,
          items: value.items.map((n) => ({ ...n, is_read: true, read_at: now })),
        });
      }
      qc.setQueryData<{ unread: number }>(
        queryKeys.notificationUnreadCount(businessId),
        { unread: 0 },
      );
      return { snapshots };
    },
    onError: (_err, _vars, ctx) => {
      for (const [key, value] of ctx?.snapshots ?? []) qc.setQueryData(key, value);
      qc.invalidateQueries({ queryKey: queryKeys.notificationUnreadCount(businessId) });
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "notifications"] });
    },
  });
}
