"use client";

import { useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Plus, Utensils } from "lucide-react";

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
import { Badge } from "@/components/ui/badge";
import { DataTable } from "@/components/tables/data-table";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { useCreateItem, useItems } from "@/features/items/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatCurrency } from "@/lib/formatters";
import type { Item } from "@/types/api";

const schema = z.object({
  name: z.string().min(1, "Name is required"),
  sku: z.string().optional(),
  external_ref: z.string().optional(),
  category: z.string().optional(),
  unit: z.string().min(1).default("each"),
  price: z.coerce.number().nonnegative().optional().or(z.literal("")),
  is_forecastable: z.boolean().default(true),
});
type FormValues = z.infer<typeof schema>;

const columnHelper = createColumnHelper<Item>();

export default function ItemsPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);
  const { data, isLoading, isError, error, refetch } = useItems(businessId, { page_size: 100 });
  const create = useCreateItem(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { unit: "each", is_forecastable: true, name: "" },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Items" />
        <NoBusinessState />
      </div>
    );
  }

  const onSubmit = async (values: FormValues) => {
    try {
      await create.mutateAsync({
        name: values.name,
        sku: values.sku || null,
        external_ref: values.external_ref || null,
        category: values.category || null,
        unit: values.unit,
        price: typeof values.price === "number" ? values.price : null,
        is_forecastable: values.is_forecastable,
      });
      toast.success("Item created");
      form.reset({ unit: "each", is_forecastable: true, name: "" });
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not create item");
    }
  };

  const columns = [
    columnHelper.accessor("name", {
      header: "Name",
      cell: (c) => <span className="font-medium">{c.getValue()}</span>,
    }),
    columnHelper.accessor("sku", { header: "SKU", cell: (c) => c.getValue() ?? "—" }),
    columnHelper.accessor("category", {
      header: "Category",
      cell: (c) => c.getValue() ?? "—",
    }),
    columnHelper.accessor("unit", { header: "Unit" }),
    columnHelper.accessor("price", {
      header: "Price",
      cell: (c) => formatCurrency(c.getValue() ?? null),
    }),
    columnHelper.accessor("external_ref", {
      header: "POS ref",
      cell: (c) => c.getValue() ?? "—",
    }),
    columnHelper.accessor("is_forecastable", {
      header: "Forecastable",
      cell: (c) =>
        c.getValue() ? <Badge variant="success">yes</Badge> : <Badge variant="outline">no</Badge>,
    }),
    columnHelper.accessor("is_active", {
      header: "Status",
      cell: (c) =>
        c.getValue() ? <Badge variant="success">active</Badge> : <Badge variant="outline">inactive</Badge>,
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Items"
        description="Menu items (or SKUs) included in demand forecasts. Mark items as forecastable to include them in forecast jobs."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New item
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create item</DialogTitle>
                <DialogDescription>
                  Items appear on the forecast and ordering pages.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <Field label="Name" error={form.formState.errors.name?.message}>
                  <Input {...form.register("name")} />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="SKU">
                    <Input {...form.register("sku")} />
                  </Field>
                  <Field label="POS external ref">
                    <Input {...form.register("external_ref")} />
                  </Field>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Category">
                    <Input {...form.register("category")} />
                  </Field>
                  <Field label="Unit">
                    <Input {...form.register("unit")} />
                  </Field>
                </div>
                <Field label="Price">
                  <Input type="number" step="0.01" {...form.register("price")} />
                </Field>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    {...form.register("is_forecastable")}
                    className="h-4 w-4 rounded border-input"
                  />
                  Include this item in forecast jobs
                </label>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={create.isPending}>
                    {create.isPending ? "Creating…" : "Create"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>All items</CardTitle>
          <CardDescription>Forecastable status drives forecast inclusion.</CardDescription>
        </CardHeader>
        <CardContent>
          {isError ? (
            <ErrorState error={error} onRetry={() => refetch()} />
          ) : !isLoading && data?.items.length === 0 ? (
            <EmptyState
              icon={Utensils}
              title="No items yet"
              description="Add the first menu item or POS SKU to begin forecasting."
              action={
                <Button onClick={() => setOpen(true)}>
                  <Plus className="h-4 w-4" /> New item
                </Button>
              }
            />
          ) : (
            <DataTable
              columns={columns}
              data={data?.items}
              isLoading={isLoading}
              emptyMessage="No items found."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-2">
      <Label>{label}</Label>
      {children}
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}
