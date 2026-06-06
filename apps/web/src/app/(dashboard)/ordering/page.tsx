"use client";

import { useState } from "react";
import Link from "next/link";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Package, Plus } from "lucide-react";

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
import { Input } from "@/components/ui/input";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  useCreateOrderRecommendation,
  useOrderRecommendations,
  useSupplierOrders,
} from "@/features/ordering/hooks";
import { useForecastJobs } from "@/features/forecasts/hooks";
import { useLocations } from "@/features/locations/hooks";
import { useSuppliers } from "@/features/suppliers/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatCurrency, formatDate, formatRelative } from "@/lib/formatters";
import type { OrderRecommendation, SupplierOrder } from "@/types/api";

const schema = z.object({
  forecast_job_id: z.string().min(1, "Pick a completed forecast"),
  location_id: z.string().min(1, "Pick a location"),
  delivery_date: z.string().optional(),
});
type FormValues = z.infer<typeof schema>;

const recCols = createColumnHelper<OrderRecommendation>();
const orderCols = createColumnHelper<SupplierOrder>();

export default function OrderingPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);

  const recommendations = useOrderRecommendations(businessId, { page_size: 50 });
  const supplierOrders = useSupplierOrders(businessId, { page_size: 100 });
  const forecastJobs = useForecastJobs(businessId, { status: "completed", page_size: 50 });
  const locations = useLocations(businessId, { page_size: 100 });
  const suppliers = useSuppliers(businessId, { page_size: 100 });
  const create = useCreateOrderRecommendation(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { forecast_job_id: "", location_id: "" },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Ordering" />
        <NoBusinessState />
      </div>
    );
  }

  const onSubmit = async (v: FormValues) => {
    try {
      await create.mutateAsync({
        forecast_job_id: v.forecast_job_id,
        location_id: v.location_id,
        delivery_date: v.delivery_date || null,
      });
      toast.success("Recommendation generated");
      form.reset({ forecast_job_id: "", location_id: "" });
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not generate recommendation");
    }
  };

  const supplierNameById = new Map(suppliers.data?.items.map((s) => [s.id, s.name]) ?? []);
  const locationNameById = new Map(locations.data?.items.map((l) => [l.id, l.name]) ?? []);

  const recColumns = [
    recCols.accessor("id", {
      header: "Recommendation",
      cell: (c) => (
        <Link
          href={`/ordering/recommendations/${c.getValue()}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {c.getValue().slice(0, 8)}
        </Link>
      ),
    }),
    recCols.accessor("recommendation_date", {
      header: "Date",
      cell: (c) => formatDate(c.getValue()),
    }),
    recCols.accessor("location_id", {
      header: "Location",
      cell: (c) => locationNameById.get(c.getValue()) ?? c.getValue().slice(0, 8),
    }),
    recCols.accessor("status", {
      header: "Status",
      cell: (c) => <StatusBadge status={c.getValue()} />,
    }),
    recCols.display({
      id: "orders",
      header: "Supplier orders",
      cell: (c) => c.row.original.supplier_orders.length,
    }),
  ];

  const orderColumns = [
    orderCols.accessor("id", {
      header: "Order",
      cell: (c) => <code className="text-xs">{c.getValue().slice(0, 8)}</code>,
    }),
    orderCols.accessor("supplier_id", {
      header: "Supplier",
      cell: (c) => supplierNameById.get(c.getValue()) ?? c.getValue().slice(0, 8),
    }),
    orderCols.accessor("status", {
      header: "Status",
      cell: (c) => <StatusBadge status={c.getValue()} />,
    }),
    orderCols.accessor("total_amount", {
      header: "Total",
      cell: (c) => formatCurrency(c.getValue() ?? null),
    }),
    orderCols.accessor("created_at", {
      header: "Created",
      cell: (c) => formatRelative(c.getValue()),
    }),
    orderCols.display({
      id: "actions",
      header: "",
      cell: (c) => (
        <Button asChild variant="ghost" size="sm">
          <Link href={`/ordering/recommendations/${c.row.original.recommendation_id}`}>
            View
          </Link>
        </Button>
      ),
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Ordering"
        description="Generate supplier order recommendations from a completed forecast, then approve and send them."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> Generate recommendation
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Generate recommendation</DialogTitle>
                <DialogDescription>
                  Pick a completed forecast and the location it covers.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <div className="space-y-2">
                  <Label>Forecast job</Label>
                  <Select onValueChange={(v) => form.setValue("forecast_job_id", v)}>
                    <SelectTrigger>
                      <SelectValue placeholder="Pick a completed forecast" />
                    </SelectTrigger>
                    <SelectContent>
                      {forecastJobs.data?.items.map((j) => (
                        <SelectItem key={j.id} value={j.id}>
                          {j.id.slice(0, 8)} · {j.horizon_days}-day
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {form.formState.errors.forecast_job_id && (
                    <p className="text-xs text-destructive">
                      {form.formState.errors.forecast_job_id.message}
                    </p>
                  )}
                </div>
                <div className="space-y-2">
                  <Label>Location</Label>
                  <Select onValueChange={(v) => form.setValue("location_id", v)}>
                    <SelectTrigger>
                      <SelectValue placeholder="Pick a location" />
                    </SelectTrigger>
                    <SelectContent>
                      {locations.data?.items.map((l) => (
                        <SelectItem key={l.id} value={l.id}>
                          {l.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Delivery date (optional)</Label>
                  <Input type="date" {...form.register("delivery_date")} />
                </div>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={create.isPending}>
                    {create.isPending ? "Generating…" : "Generate"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Tabs defaultValue="recommendations">
        <TabsList>
          <TabsTrigger value="recommendations">Recommendations</TabsTrigger>
          <TabsTrigger value="supplier-orders">Supplier orders</TabsTrigger>
        </TabsList>

        <TabsContent value="recommendations">
          <Card>
            <CardHeader>
              <CardTitle>Recent recommendations</CardTitle>
              <CardDescription>
                Click a recommendation to review supplier order groups, approve, and send.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {recommendations.isError ? (
                <ErrorState
                  error={recommendations.error}
                  onRetry={() => recommendations.refetch()}
                />
              ) : !recommendations.isLoading &&
                recommendations.data?.items.length === 0 ? (
                <EmptyState
                  icon={Package}
                  title="No recommendations yet"
                  description="Generate one once you have a completed forecast and inventory snapshots."
                  action={
                    <Button onClick={() => setOpen(true)}>
                      <Plus className="h-4 w-4" /> Generate recommendation
                    </Button>
                  }
                />
              ) : (
                <DataTable
                  columns={recColumns}
                  data={recommendations.data?.items}
                  isLoading={recommendations.isLoading}
                  emptyMessage="No recommendations."
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="supplier-orders">
          <Card>
            <CardHeader>
              <CardTitle>All supplier orders</CardTitle>
              <CardDescription>
                Filtered by recency. Use the recommendation page to approve and send.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {supplierOrders.isError ? (
                <ErrorState
                  error={supplierOrders.error}
                  onRetry={() => supplierOrders.refetch()}
                />
              ) : (
                <DataTable
                  columns={orderColumns}
                  data={supplierOrders.data?.items}
                  isLoading={supplierOrders.isLoading}
                  emptyMessage="No supplier orders yet."
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
