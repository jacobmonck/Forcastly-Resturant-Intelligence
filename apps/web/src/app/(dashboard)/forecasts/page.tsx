"use client";

import { useState } from "react";
import Link from "next/link";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { LineChart, Plus } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { DataTable } from "@/components/tables/data-table";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import { ForecastEngineLeaderboardCard } from "@/features/forecast-engine/leaderboard-card";
import { useCreateForecastJob, useForecastJobs } from "@/features/forecasts/hooks";
import { TrainedModelsCard } from "@/features/trained-models/registry-card";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDate, formatRelative } from "@/lib/formatters";
import type { ForecastJob } from "@/types/api";

const schema = z.object({
  horizon_days: z.coerce.number().min(1).max(30),
});
type FormValues = z.infer<typeof schema>;

const columnHelper = createColumnHelper<ForecastJob>();

export default function ForecastsPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);
  const { data, isLoading, isError, error, refetch } = useForecastJobs(businessId, {
    page_size: 50,
  });
  const create = useCreateForecastJob(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { horizon_days: 7 },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Forecasts" />
        <NoBusinessState />
      </div>
    );
  }

  const onSubmit = async (values: FormValues) => {
    try {
      const created = await create.mutateAsync({ horizon_days: values.horizon_days });
      toast.success("Forecast job queued");
      form.reset({ horizon_days: 7 });
      setOpen(false);
      void created;
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not queue forecast");
    }
  };

  const columns = [
    columnHelper.accessor("id", {
      header: "Job",
      cell: (c) => (
        <Link
          href={`/forecasts/jobs/${c.getValue()}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {c.getValue().slice(0, 8)}
        </Link>
      ),
    }),
    columnHelper.accessor("status", {
      header: "Status",
      cell: (c) => <StatusBadge status={c.getValue()} />,
    }),
    columnHelper.accessor("horizon_days", { header: "Horizon (days)" }),
    columnHelper.accessor("engine", {
      header: "Engine",
      cell: (c) =>
        c.getValue() ? (
          <span className="capitalize">{(c.getValue() as string).replace("_", " ")}</span>
        ) : (
          <span className="text-muted-foreground">—</span>
        ),
    }),
    columnHelper.accessor("forecast_start_date", {
      header: "Start",
      cell: (c) => (c.getValue() ? formatDate(c.getValue() as string) : "—"),
    }),
    columnHelper.accessor("forecast_end_date", {
      header: "End",
      cell: (c) => (c.getValue() ? formatDate(c.getValue() as string) : "—"),
    }),
    columnHelper.accessor("queued_at", {
      header: "Queued",
      cell: (c) => formatRelative(c.getValue()),
    }),
    columnHelper.accessor("completed_at", {
      header: "Completed",
      cell: (c) => (c.getValue() ? formatRelative(c.getValue() as string) : "—"),
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Forecasts"
        description="Run demand forecasts using the champion engine for this business. Jobs run in the background; status polls automatically."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New forecast job
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create forecast job</DialogTitle>
                <DialogDescription>
                  The job runs against all forecastable items and active locations.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <div className="space-y-2">
                  <Label>Horizon</Label>
                  <Select
                    defaultValue="7"
                    onValueChange={(v) => form.setValue("horizon_days", Number(v))}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Horizon" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="7">7 days</SelectItem>
                      <SelectItem value="14">14 days</SelectItem>
                      <SelectItem value="30">30 days</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={create.isPending}>
                    {create.isPending ? "Queueing…" : "Queue job"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <ForecastEngineLeaderboardCard businessId={businessId} />

      <TrainedModelsCard businessId={businessId} />

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            Forecast jobs
            {data?.items.some(
              (j) => j.status === "queued" || j.status === "running",
            ) && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-emerald-700">
                <span className="relative inline-flex h-1.5 w-1.5">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-75" />
                  <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
                </span>
                Live
              </span>
            )}
          </CardTitle>
          <CardDescription>
            Click a job ID to drill into results, chart, and CSV export.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isError ? (
            <ErrorState error={error} onRetry={() => refetch()} />
          ) : !isLoading && data?.items.length === 0 ? (
            <EmptyState
              icon={LineChart}
              title="No forecast jobs yet"
              description="Queue your first forecast job to see results here."
              action={
                <Button onClick={() => setOpen(true)}>
                  <Plus className="h-4 w-4" /> New forecast job
                </Button>
              }
            />
          ) : (
            <DataTable
              columns={columns}
              data={data?.items}
              isLoading={isLoading}
              emptyMessage="No jobs found."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
