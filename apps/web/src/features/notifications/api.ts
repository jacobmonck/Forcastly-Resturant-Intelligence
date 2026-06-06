import { apiFetch } from "@/lib/api/client";
import type { Notification, Paginated, UUID } from "@/types/api";

export const notificationsApi = {
  list: (
    businessId: UUID,
    params: { unread_only?: boolean; page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<Notification>>(`/businesses/${businessId}/notifications`, {
      query: params,
    }),
  markRead: (businessId: UUID, notificationId: UUID) =>
    apiFetch<Notification>(
      `/businesses/${businessId}/notifications/${notificationId}/read`,
      { method: "PATCH" },
    ),
  markAllRead: (businessId: UUID) =>
    apiFetch<{ updated: number }>(`/businesses/${businessId}/notifications/mark-all-read`, {
      method: "POST",
    }),
  unreadCount: (businessId: UUID) =>
    apiFetch<{ unread: number }>(`/businesses/${businessId}/notifications/unread-count`),
};
