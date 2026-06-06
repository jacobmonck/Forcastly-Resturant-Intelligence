"use client";

import Link from "next/link";
import { Bell, Check } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import {
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
  useNotifications,
} from "@/features/notifications/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatRelative } from "@/lib/formatters";

function referenceHref(refType: string | null, refId: string | null): string | null {
  if (!refType || !refId) return null;
  switch (refType) {
    case "forecast_job":
      return `/forecasts/jobs/${refId}`;
    case "backtest_job":
      return `/backtests/jobs/${refId}`;
    case "order_recommendation":
      return `/ordering/recommendations/${refId}`;
    case "supplier_order":
      return `/ordering`;
    default:
      return null;
  }
}

export default function NotificationsPage() {
  const businessId = useActiveBusinessId();
  const notifications = useNotifications(businessId, { page_size: 100 });
  const markRead = useMarkNotificationRead(businessId ?? "");
  const markAll = useMarkAllNotificationsRead(businessId ?? "");

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Notifications" />
        <NoBusinessState />
      </div>
    );
  }

  const onMarkAll = async () => {
    try {
      const res = await markAll.mutateAsync();
      toast.success(`Marked ${res.updated} as read`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not mark as read");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notifications"
        description="System events about forecasts, ordering, and integrations."
        actions={
          <Button variant="outline" onClick={onMarkAll} disabled={markAll.isPending}>
            <Check className="h-4 w-4" /> Mark all read
          </Button>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>All notifications</CardTitle>
          <CardDescription>Most recent first.</CardDescription>
        </CardHeader>
        <CardContent>
          {notifications.isError ? (
            <ErrorState
              error={notifications.error}
              onRetry={() => notifications.refetch()}
            />
          ) : !notifications.isLoading && notifications.data?.items.length === 0 ? (
            <EmptyState
              icon={Bell}
              title="All caught up"
              description="You have no notifications."
            />
          ) : (
            <ul className="divide-y">
              {notifications.data?.items.map((n) => {
                const href = referenceHref(n.reference_type, n.reference_id);
                return (
                  <li key={n.id} className="flex items-start gap-3 py-3">
                    <Bell className="mt-0.5 h-4 w-4 text-muted-foreground" />
                    <div className="flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium">{n.title}</span>
                        <div className="flex items-center gap-2">
                          {!n.is_read && <Badge variant="secondary">new</Badge>}
                          <span className="text-xs text-muted-foreground">
                            {formatRelative(n.created_at)}
                          </span>
                        </div>
                      </div>
                      {n.body && (
                        <p className="mt-1 text-sm text-muted-foreground">{n.body}</p>
                      )}
                      <div className="mt-1 flex items-center gap-3 text-xs">
                        {href && (
                          <Link href={href} className="text-primary underline-offset-4 hover:underline">
                            Open
                          </Link>
                        )}
                        {!n.is_read && (
                          <button
                            onClick={() => markRead.mutate(n.id)}
                            className="text-muted-foreground hover:text-foreground"
                          >
                            Mark read
                          </button>
                        )}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
