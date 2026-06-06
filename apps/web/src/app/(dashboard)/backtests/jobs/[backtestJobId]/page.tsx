"use client";

import { use, useMemo, useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { Loader2 } from "lucide-react";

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
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { DataTable } from "@/components/tables/data-table";
import { BacktestChart } from "@/components/charts/backtest-chart";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import {
  useBacktestJob,
  useBacktestMetrics,
  useBacktestResults,
} from "@/features/backtests/hooks";
import { useItems } from "@/features/items/hooks";
import { useLocations } from "@/features/locations/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatDate, formatNumber } from "@/lib/formatters";
import type { BacktestResult } from "@/types/api";

const columnHelper = createColumnHelper<BacktestResult>();

interface PageProps {
  params: Promise<{ backtestJobId: string }>;
}

export default function BacktestDetailPage({ params }: PageProps) {
  const { backtestJobId } = use(params);
  const businessId = useActiveBusinessId();
  const [locationFilter, setLocationFilter] = useState("all");
  const [itemFilter, setItemFilter] = useState("all");

  const job = useBacktestJob(businessId, backtestJobId);
  const isComplete = job.data?.status === "completed";
  const metrics = useBacktestMetrics(businessId, backtestJobId, { enabled: isComplete });
  const results = useBacktestResults(
    businessId,
    backtestJobId,
    { page_size: 1000 },
    { enabled: isComplete },
  );
  const locations = useLocations(businessId, { page_size: 200 });
  const items = useItems(businessId, { page_size: 500 });

  const rows = useMemo(() => results.data?.items ?? [], [results.data]);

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

  const overall = metrics.data?.find((m) => m.scope === "overall");
  const itemScoped = (metrics.data ?? []).filter((m) => m.scope === "item");

  const locationIds = useMemo(
    () => Array.from(new Set(rows.map((r) => r.location_id))),
    [rows],
  );
  const itemIds = useMemo(() => Array.from(new Set(rows.map((r) => r.item_id))), [rows]);

  const filteredRows = useMemo(
    () =>
      rows.filter(
        (r) =>
          (locationFilter === "all" || r.location_id === locationFilter) &&
          (itemFilter === "all" || r.item_id === itemFilter),
      ),
    [rows, locationFilter, itemFilter],
  );

  const chartSeries = useMemo(() => {
    const byDate = new Map<
      string,
      { actual: number; expected: number; low: number; high: number }
    >();
    for (const r of filteredRows) {
      const prev = byDate.get(r.date) ?? { actual: 0, expected: 0, low: 0, high: 0 };
      byDate.set(r.date, {
        actual: prev.actual + r.actual_units,
        expected: prev.expected + r.predicted_units_expected,
        low: prev.low + r.predicted_units_low,
        high: prev.high + r.predicted_units_high,
      });
    }
    return Array.from(byDate.entries())
      .sort(([a], [b]) => (a < b ? -1 : 1))
      .map(([date, v]) => ({ date, ...v }));
  }, [filteredRows]);

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Backtest detail" />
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
    columnHelper.accessor("actual_units", {
      header: "Actual",
      cell: (c) => formatNumber(c.getValue(), 1),
    }),
    columnHelper.accessor("predicted_units_expected", {
      header: "Predicted",
      cell: (c) => formatNumber(c.getValue(), 1),
    }),
    columnHelper.display({
      id: "error",
      header: "Error",
      cell: (c) =>
        formatNumber(
          c.row.original.actual_units - c.row.original.predicted_units_expected,
          1,
        ),
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Backtest ${backtestJobId.slice(0, 8)}`}
        description="Holdout metrics and per-row predictions vs actuals."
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
                <CardDescription className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span>
                    Engine:{" "}
                    <span className="capitalize font-medium text-foreground">
                      {job.data.engine ? job.data.engine.replace("_", " ") : "—"}
                    </span>
                  </span>
                  <span>·</span>
                  <span>
                    Model: <code>{job.data.model_id}</code>
                  </span>
                  <span>·</span>
                  <span>Holdout: {job.data.holdout_days} days</span>
                  {job.data.is_evaluation && (
                    <Badge variant="outline" className="ml-1">
                      Evaluator run
                    </Badge>
                  )}
                </CardDescription>
              </div>
              <StatusBadge status={job.data.status} />
            </CardHeader>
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
              <AlertDescription>Polling for completion automatically.</AlertDescription>
            </Alert>
          )}

          {isComplete && (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <MetricCard label="MAE" value={overall?.mae} />
                <MetricCard label="RMSE" value={overall?.rmse} />
                <MetricCard label="WAPE" value={overall?.wape} suffix="%" multiplier={100} />
                <MetricCard label="Mean error" value={overall?.mean_error} />
                <Card>
                  <CardContent className="flex flex-col gap-1 p-4">
                    <span className="text-xs uppercase tracking-wide text-muted-foreground">
                      Bias
                    </span>
                    <Badge variant="secondary">{overall?.bias_direction ?? "—"}</Badge>
                    <span className="text-xs text-muted-foreground">
                      n = {overall?.n_observations ?? 0}
                    </span>
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader className="flex flex-row items-end justify-between space-y-0">
                  <div>
                    <CardTitle>Actual vs predicted</CardTitle>
                    <CardDescription>
                      Aggregated across filters. Use the dropdowns to drill down.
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
                  <BacktestChart data={chartSeries} />
                </CardContent>
              </Card>

              {itemScoped.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle>Worst-performing items</CardTitle>
                    <CardDescription>Ranked by WAPE (descending).</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-left text-xs uppercase text-muted-foreground">
                          <th className="py-1">Item</th>
                          <th className="py-1">MAE</th>
                          <th className="py-1">RMSE</th>
                          <th className="py-1">WAPE</th>
                          <th className="py-1">Bias</th>
                          <th className="py-1">N</th>
                        </tr>
                      </thead>
                      <tbody>
                        {[...itemScoped]
                          .sort((a, b) => (b.wape ?? 0) - (a.wape ?? 0))
                          .slice(0, 10)
                          .map((m) => (
                            <tr key={m.id} className="border-t">
                              <td className="py-2">
                                {m.item_id ? itemLabel(m.item_id) : "—"}
                              </td>
                              <td>{formatNumber(m.mae, 2)}</td>
                              <td>{formatNumber(m.rmse, 2)}</td>
                              <td>{m.wape != null ? `${(m.wape * 100).toFixed(1)}%` : "—"}</td>
                              <td>{m.bias_direction ?? "—"}</td>
                              <td>{m.n_observations}</td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </CardContent>
                </Card>
              )}

              <Card>
                <CardHeader>
                  <CardTitle>Row-level results</CardTitle>
                  <CardDescription>
                    {filteredRows.length} of {rows.length} after filters.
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

function MetricCard({
  label,
  value,
  suffix,
  multiplier = 1,
}: {
  label: string;
  value: number | null | undefined;
  suffix?: string;
  multiplier?: number;
}) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-1 p-4">
        <span className="text-xs uppercase tracking-wide text-muted-foreground">{label}</span>
        <span className="text-2xl font-semibold">
          {value == null ? "—" : `${formatNumber(value * multiplier, 2)}${suffix ?? ""}`}
        </span>
      </CardContent>
    </Card>
  );
}
