"use client";

import { useState } from "react";
import Link from "next/link";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { BarChart3, Plus } from "lucide-react";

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
import { useBacktestJobs, useCreateBacktestJob } from "@/features/backtests/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatRelative } from "@/lib/formatters";
import type { BacktestJob } from "@/types/api";

const schema = z.object({
  holdout_days: z.coerce.number().min(7).max(30),
});
type FormValues = z.infer<typeof schema>;

const columnHelper = createColumnHelper<BacktestJob>();

export default function BacktestsPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);
  const { data, isLoading, isError, error, refetch } = useBacktestJobs(businessId, {
    page_size: 50,
  });
  const create = useCreateBacktestJob(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { holdout_days: 7 },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Backtests" />
        <NoBusinessState />
      </div>
    );
  }

  const onSubmit = async (values: FormValues) => {
    try {
      await create.mutateAsync({ holdout_days: values.holdout_days });
      toast.success("Backtest job queued");
      form.reset({ holdout_days: 7 });
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not queue backtest");
    }
  };

  const columns = [
    columnHelper.accessor("id", {
      header: "Job",
      cell: (c) => (
        <Link
          href={`/backtests/jobs/${c.getValue()}`}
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
    columnHelper.accessor("holdout_days", { header: "Holdout (days)" }),
    columnHelper.accessor("engine", {
      header: "Engine",
      cell: (c) =>
        c.getValue() ? (
          <span className="capitalize">{(c.getValue() as string).replace("_", " ")}</span>
        ) : (
          <span className="text-muted-foreground">—</span>
        ),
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
        title="Backtests"
        description="Evaluate the active forecast engine against held-out historical sales. MAE, RMSE, WAPE, and bias are reported per job."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New backtest job
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create backtest job</DialogTitle>
                <DialogDescription>
                  Pick the holdout window the model will be evaluated against.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <div className="space-y-2">
                  <Label>Holdout</Label>
                  <Select
                    defaultValue="7"
                    onValueChange={(v) => form.setValue("holdout_days", Number(v))}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Holdout" />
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

      <Card>
        <CardHeader>
          <CardTitle>Backtest jobs</CardTitle>
          <CardDescription>
            Drill into a job for metrics, results, and the actual-vs-predicted chart.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isError ? (
            <ErrorState error={error} onRetry={() => refetch()} />
          ) : !isLoading && data?.items.length === 0 ? (
            <EmptyState
              icon={BarChart3}
              title="No backtest jobs yet"
              description="Queue a backtest after collecting at least 30 days of historical sales."
              action={
                <Button onClick={() => setOpen(true)}>
                  <Plus className="h-4 w-4" /> New backtest job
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
