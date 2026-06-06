"use client";

import { use, useMemo, useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { Download, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { DataTable } from "@/components/tables/data-table";
import { DemandChart } from "@/components/charts/demand-chart";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { useForecastJob, useForecastResults } from "@/features/forecasts/hooks";
import { useItems } from "@/features/items/hooks";
import { useLocations } from "@/features/locations/hooks";
import { forecastsApi } from "@/features/forecasts/api";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatDate, formatDateTime, formatNumber, formatRelative } from "@/lib/formatters";
import type { ForecastResult } from "@/types/api";

const columnHelper = createColumnHelper<ForecastResult>();

interface PageProps {
  params: Promise<{ forecastJobId: string }>;
}

export default function ForecastDetailPage({ params }: PageProps) {
  const { forecastJobId } = use(params);
  const businessId = useActiveBusinessId();

  const job = useForecastJob(businessId, forecastJobId);
  const [locationFilter, setLocationFilter] = useState<string>("all");
  const [itemFilter, setItemFilter] = useState<string>("all");
  const [downloading, setDownloading] = useState(false);

  const isComplete = job.data?.status === "completed";

  const results = useForecastResults(
    businessId,
    forecastJobId,
    { page_size: 1000 },
    { enabled: isComplete },
  );
  const locations = useLocations(businessId, { page_size: 200 });
  const items = useItems(businessId, { page_size: 500 });

  const allRows = useMemo(() => results.data?.items ?? [], [results.data]);

  const locationNameById = useMemo(
    () => new Map(locations.data?.items.map((l) => [l.id, l.name]) ?? []),
    [locations.data],
  );
  const itemNameById = useMemo(
    () => new Map(items.data?.items.map((i) => [i.id, i.name]) ?? []),
    [items.data],
  );
  const locationLabel = (id: string) => locationNameById.get(id) ?? id.slice(0, 8);
  const itemLabel = (id: string) => itemNameById.get(id) ?? id.slice(0, 8);

  const locationIds = useMemo(
    () => Array.from(new Set(allRows.map((r) => r.location_id))),
    [allRows],
  );
  const itemIds = useMemo(
    () => Array.from(new Set(allRows.map((r) => r.item_id))),
    [allRows],
  );

  const filteredRows = useMemo(
    () =>
      allRows.filter(
        (r) =>
          (locationFilter === "all" || r.location_id === locationFilter) &&
          (itemFilter === "all" || r.item_id === itemFilter),
      ),
    [allRows, locationFilter, itemFilter],
  );

  const chartSeries = useMemo(() => {
    const byDate = new Map<string, { expected: number; low: number; high: number }>();
    for (const r of filteredRows) {
      const prev = byDate.get(r.date) ?? { expected: 0, low: 0, high: 0 };
      byDate.set(r.date, {
        expected: prev.expected + r.predicted_units_expected,
        low: prev.low + r.predicted_units_low,
        high: prev.high + r.predicted_units_high,
      });
    }
    return Array.from(byDate.entries())
      .sort(([a], [b]) => (a < b ? -1 : 1))
      .map(([date, v]) => ({ date, ...v }));
  }, [filteredRows]);

  const handleDownload = async () => {
    if (!businessId) return;
    setDownloading(true);
    try {
      const blob = await forecastsApi.downloadResultsCsv(businessId, forecastJobId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `forecast-${forecastJobId}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Download failed");
    } finally {
      setDownloading(false);
    }
  };

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Forecast detail" />
        <NoBusinessState />
      </div>
    );
  }

  const columns = [
    columnHelper.accessor("date", { header: "Date", cell: (c) => formatDate(c.getValue()) }),
    columnHelper.accessor("location_id", {
      header: "Location",
      cell: (c) => locationLabel(c.getValue()),
    }),
    columnHelper.accessor("item_id", {
      header: "Item",
      cell: (c) => itemLabel(c.getValue()),
    }),
    columnHelper.accessor("predicted_units_low", {
      header: "Low",
      cell: (c) => formatNumber(c.getValue(), 1),
    }),
    columnHelper.accessor("predicted_units_expected", {
      header: "Expected",
      cell: (c) => <strong>{formatNumber(c.getValue(), 1)}</strong>,
    }),
    columnHelper.accessor("predicted_units_high", {
      header: "High",
      cell: (c) => formatNumber(c.getValue(), 1),
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Forecast ${forecastJobId.slice(0, 8)}`}
        description="Status, results, and uncertainty for this forecast run."
        actions={
          isComplete && (
            <Button onClick={handleDownload} disabled={downloading} variant="outline">
              {downloading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Export CSV
            </Button>
          )
        }
      />

      {job.isError ? (
        <ErrorState error={job.error} onRetry={() => job.refetch()} />
      ) : job.isLoading || !job.data ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            Loading job…
          </CardContent>
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Job metadata</CardTitle>
                <CardDescription>
                  Model: <code>{job.data.model_id}</code>
                </CardDescription>
              </div>
              <StatusBadge status={job.data.status} />
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <Stat label="Horizon" value={`${job.data.horizon_days} days`} />
              <Stat
                label="Engine"
                value={
                  job.data.engine ? (
                    <span className="capitalize">
                      {job.data.engine.replace("_", " ")}
                    </span>
                  ) : (
                    "—"
                  )
                }
              />
              <Stat
                label="Forecast window"
                value={
                  job.data.forecast_start_date && job.data.forecast_end_date
                    ? `${formatDate(job.data.forecast_start_date)} → ${formatDate(job.data.forecast_end_date)}`
                    : "—"
                }
              />
              <Stat label="Queued" value={formatDateTime(job.data.queued_at)} />
              <Stat
                label="Completed"
                value={
                  job.data.completed_at
                    ? `${formatRelative(job.data.completed_at)}`
                    : "—"
                }
              />
            </CardContent>
          </Card>

          {job.data.status === "failed" && (
            <Alert variant="destructive">
              <AlertTitle>Job failed</AlertTitle>
              <AlertDescription>
                {job.data.error_message ?? "No error message provided."}
              </AlertDescription>
            </Alert>
          )}

          {(job.data.status === "queued" || job.data.status === "running") && (
            <Alert>
              <Loader2 className="h-4 w-4 animate-spin" />
              <AlertTitle>{job.data.status === "queued" ? "Queued" : "Running"}</AlertTitle>
              <AlertDescription>
                Polling for completion automatically. Results appear when the engine finishes.
              </AlertDescription>
            </Alert>
          )}

          {isComplete && (
            <>
              <Card>
                <CardHeader className="flex flex-row items-end justify-between space-y-0">
                  <div>
                    <CardTitle>Expected demand</CardTitle>
                    <CardDescription>
                      Solid line: expected. Shaded band: low/high uncertainty.
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Select value={locationFilter} onValueChange={setLocationFilter}>
                      <SelectTrigger className="h-8 w-44">
                        <SelectValue placeholder="All locations" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All locations</SelectItem>
                        {locationIds.map((id) => (
                          <SelectItem key={id} value={id}>
                            {locationLabel(id)}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Select value={itemFilter} onValueChange={setItemFilter}>
                      <SelectTrigger className="h-8 w-44">
                        <SelectValue placeholder="All items" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All items</SelectItem>
                        {itemIds.map((id) => (
                          <SelectItem key={id} value={id}>
                            {itemLabel(id)}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </CardHeader>
                <CardContent>
                  <DemandChart data={chartSeries} height={320} />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Result rows</CardTitle>
                  <CardDescription>
                    {filteredRows.length} of {allRows.length} rows after filters.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {results.isError ? (
                    <ErrorState error={results.error} onRetry={() => results.refetch()} />
                  ) : (
                    <DataTable
                      columns={columns}
                      data={filteredRows}
                      isLoading={results.isLoading}
                      emptyMessage="No rows match the current filters."
                    />
                  )}
                </CardContent>
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="text-sm font-medium">{value}</p>
    </div>
  );
}
