"use client";

import Link from "next/link";
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  CloudSun,
  LineChart as LineChartIcon,
  Mail,
  Package,
  Plug,
  TrendingUp,
} from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DemandChart } from "@/components/charts/demand-chart";
import { EmptyState } from "@/components/empty-states/empty-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { SkeletonCard } from "@/components/empty-states/skeleton-card";
import { ErrorState } from "@/components/error-states/error-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import { useDashboardSummary } from "@/features/dashboard/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatCurrency, formatDate, formatRelative } from "@/lib/formatters";

export default function DashboardPage() {
  const businessId = useActiveBusinessId();
  const { data, isLoading, isError, error, refetch } = useDashboardSummary(businessId);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Live demand outlook, risks, and integration health for the selected business."
      />

      {!businessId ? (
        <NoBusinessState />
      ) : isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} rows={2} />
          ))}
        </div>
      ) : isError ? (
        <ErrorState error={error} onRetry={() => refetch()} variant="block" />
      ) : data ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <SummaryCard
              tone="violet"
              icon={LineChartIcon}
              label="Latest forecast"
              value={
                data.latest_forecast
                  ? `${data.latest_forecast.horizon_days}-day horizon`
                  : "No forecasts yet"
              }
              hint={
                data.latest_forecast
                  ? `Completed ${formatRelative(data.latest_forecast.completed_at)}`
                  : "Create a forecast job to get started"
              }
              action={
                <Button asChild size="sm" variant="ghost">
                  <Link href="/forecasts">View forecasts</Link>
                </Button>
              }
            />
            <SummaryCard
              tone="rose"
              icon={AlertTriangle}
              label="Stockout risk"
              value={data.stockout_risk_count}
              hint="Ingredients with demand above on-hand"
            />
            <SummaryCard
              tone="amber"
              icon={TrendingUp}
              label="Waste risk"
              value={data.waste_risk_count}
              hint="Ingredients with on-hand far above demand"
            />
            <SummaryCard
              tone="emerald"
              icon={Package}
              label="Pending supplier orders"
              value={data.pending_supplier_order_count}
              hint="Draft or approved orders awaiting send"
              action={
                <Button asChild size="sm" variant="ghost">
                  <Link href="/ordering">Review</Link>
                </Button>
              }
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Upcoming demand</CardTitle>
                <CardDescription>
                  Aggregated forecast across all items and locations.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {data.upcoming_demand.length ? (
                  <DemandChart
                    data={data.upcoming_demand.map((p) => ({
                      date: p.date,
                      expected: p.expected_units,
                      low: p.low_units,
                      high: p.high_units,
                    }))}
                  />
                ) : (
                  <EmptyState
                    icon={LineChartIcon}
                    title="No demand to chart"
                    description="Run a forecast job to see expected demand here."
                    action={
                      <Button asChild>
                        <Link href="/forecasts">Create forecast</Link>
                      </Button>
                    }
                  />
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Top high-demand items</CardTitle>
                <CardDescription>By expected units across the horizon.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {data.top_high_demand_items.length ? (
                  data.top_high_demand_items.map((item) => (
                    <div
                      key={`${item.item_id}-${item.location_id}`}
                      className="flex items-center justify-between text-sm"
                    >
                      <span className="font-medium">
                        {item.item_name ?? item.item_id.slice(0, 8)}
                      </span>
                      <span className="text-muted-foreground">
                        {item.expected_units.toFixed(0)} units
                      </span>
                    </div>
                  ))
                ) : (
                  <p className="text-sm text-muted-foreground">No items to highlight.</p>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Pending supplier orders</CardTitle>
                <CardDescription>
                  Draft and approved orders. Send to suppliers from Ordering.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {data.pending_supplier_orders.length ? (
                  <ul className="divide-y">
                    {data.pending_supplier_orders.map((so) => (
                      <li key={so.id} className="flex items-center justify-between py-2">
                        <div className="flex flex-col">
                          <span className="text-sm font-medium">
                            Order {so.id.slice(0, 8)}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {formatDate(so.created_at)}
                          </span>
                        </div>
                        <div className="flex items-center gap-3">
                          {so.total_amount != null && (
                            <span className="text-sm">{formatCurrency(so.total_amount)}</span>
                          )}
                          <StatusBadge status={so.status} />
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">No pending orders.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recent notifications</CardTitle>
                <CardDescription>
                  {data.unread_notification_count} unread
                </CardDescription>
              </CardHeader>
              <CardContent>
                {data.recent_notifications.length ? (
                  <ul className="divide-y">
                    {data.recent_notifications.map((n) => (
                      <li key={n.id} className="flex items-start gap-3 py-2">
                        <Bell className="mt-0.5 h-4 w-4 text-muted-foreground" />
                        <div className="flex-1">
                          <div className="flex items-center justify-between">
                            <span className="text-sm font-medium">{n.title}</span>
                            {!n.is_read && <Badge variant="secondary">new</Badge>}
                          </div>
                          {n.body && (
                            <p className="text-xs text-muted-foreground line-clamp-2">
                              {n.body}
                            </p>
                          )}
                          <p className="text-[11px] text-muted-foreground">
                            {formatRelative(n.created_at)}
                          </p>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">All caught up.</p>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Integration health</CardTitle>
              <CardDescription>POS, weather, and email providers.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-3">
              <IntegrationTile
                icon={Plug}
                label="POS"
                ok={data.integrations.pos_connected}
                detail={
                  data.integrations.pos_connected
                    ? `Last sync ${formatRelative(data.integrations.pos_last_sync_at)}`
                    : "Not connected"
                }
                failures={data.integrations.pos_recent_failures}
                href="/integrations/pos"
              />
              <IntegrationTile
                icon={CloudSun}
                label="Weather"
                ok={data.integrations.weather_locations_with_coverage > 0}
                detail={`${data.integrations.weather_locations_with_coverage} location${
                  data.integrations.weather_locations_with_coverage === 1 ? "" : "s"
                } covered`}
                warningDetail={
                  data.integrations.weather_locations_missing_coordinates > 0
                    ? `${data.integrations.weather_locations_missing_coordinates} missing coordinates`
                    : undefined
                }
                href="/integrations/weather"
              />
              <IntegrationTile
                icon={Mail}
                label="Email"
                ok={data.integrations.email_configured}
                detail={`Provider: ${data.integrations.email_provider}`}
                failures={data.integrations.email_recent_failures}
                href="/integrations/email"
              />
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
}

type SummaryTone = "violet" | "rose" | "amber" | "emerald" | "sky";

const TONE_CLASSES: Record<
  SummaryTone,
  { iconBg: string; iconText: string; ring: string }
> = {
  violet: {
    iconBg: "bg-violet-100",
    iconText: "text-violet-600",
    ring: "ring-violet-200/50",
  },
  rose: {
    iconBg: "bg-rose-100",
    iconText: "text-rose-600",
    ring: "ring-rose-200/50",
  },
  amber: {
    iconBg: "bg-amber-100",
    iconText: "text-amber-600",
    ring: "ring-amber-200/50",
  },
  emerald: {
    iconBg: "bg-emerald-100",
    iconText: "text-emerald-600",
    ring: "ring-emerald-200/50",
  },
  sky: {
    iconBg: "bg-sky-100",
    iconText: "text-sky-600",
    ring: "ring-sky-200/50",
  },
};

function SummaryCard({
  tone,
  icon: Icon,
  label,
  value,
  hint,
  action,
}: {
  tone: SummaryTone;
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: number | string;
  hint?: string;
  action?: React.ReactNode;
}) {
  const t = TONE_CLASSES[tone];
  return (
    <Card className={`ring-1 ${t.ring}`}>
      <CardContent className="flex items-start justify-between p-4">
        <div className="flex flex-col gap-1">
          <span className="text-xs uppercase tracking-wide text-muted-foreground">{label}</span>
          <span className="text-2xl font-semibold">{value}</span>
          {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
          {action}
        </div>
        <div className={`rounded-lg p-2.5 ${t.iconBg} ${t.iconText}`}>
          <Icon className="h-5 w-5" />
        </div>
      </CardContent>
    </Card>
  );
}

function IntegrationTile({
  icon: Icon,
  label,
  ok,
  detail,
  warningDetail,
  failures = 0,
  href,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  ok: boolean;
  detail: string;
  warningDetail?: string;
  failures?: number;
  href: string;
}) {
  return (
    <Link
      href={href}
      className="flex items-start gap-3 rounded-lg border p-3 transition-colors hover:border-primary/30 hover:bg-accent/40"
    >
      <div
        className={`rounded-md p-2 ${
          ok ? "bg-emerald-100 text-emerald-600" : "bg-amber-100 text-amber-600"
        }`}
      >
        <Icon className="h-4 w-4" />
      </div>
      <div className="flex flex-1 flex-col">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium">{label}</span>
          {ok ? (
            <Badge variant="success">
              <CheckCircle2 className="mr-1 h-3 w-3" /> healthy
            </Badge>
          ) : (
            <Badge variant="warning">attention</Badge>
          )}
        </div>
        <p className="text-xs text-muted-foreground">{detail}</p>
        {warningDetail && (
          <p className="text-xs text-warning">{warningDetail}</p>
        )}
        {failures > 0 && (
          <p className="text-xs text-destructive">{failures} recent failure(s)</p>
        )}
      </div>
    </Link>
  );
}
