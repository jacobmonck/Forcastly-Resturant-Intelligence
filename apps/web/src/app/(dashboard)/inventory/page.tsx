"use client";

import { useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Boxes, Plus } from "lucide-react";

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
import { useCreateInventorySnapshot, useInventory } from "@/features/inventory/hooks";
import { useIngredients } from "@/features/recipes/hooks";
import { useLocations } from "@/features/locations/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDate, formatNumber } from "@/lib/formatters";
import type { InventorySnapshot } from "@/types/api";

const schema = z.object({
  location_id: z.string().min(1, "Pick a location"),
  ingredient_id: z.string().min(1, "Pick an ingredient"),
  snapshot_date: z.string().min(1, "Date is required"),
  quantity_on_hand: z.coerce.number().nonnegative(),
  unit: z.string().min(1).default("each"),
  notes: z.string().optional(),
});
type FormValues = z.infer<typeof schema>;

const columnHelper = createColumnHelper<InventorySnapshot>();

export default function InventoryPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);
  const [locationFilter, setLocationFilter] = useState<string>("all");

  const locations = useLocations(businessId, { page_size: 100 });
  const ingredients = useIngredients(businessId, { page_size: 200 });
  const inventory = useInventory(businessId, {
    location_id: locationFilter !== "all" ? locationFilter : undefined,
    page_size: 200,
  });
  const create = useCreateInventorySnapshot(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { unit: "each", snapshot_date: new Date().toISOString().slice(0, 10) },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Inventory" />
        <NoBusinessState />
      </div>
    );
  }

  const onSubmit = async (v: FormValues) => {
    try {
      await create.mutateAsync({
        location_id: v.location_id,
        ingredient_id: v.ingredient_id,
        snapshot_date: v.snapshot_date,
        quantity_on_hand: v.quantity_on_hand,
        unit: v.unit,
        notes: v.notes || null,
      });
      toast.success("Snapshot recorded");
      form.reset({
        unit: "each",
        snapshot_date: new Date().toISOString().slice(0, 10),
        location_id: "",
        ingredient_id: "",
        quantity_on_hand: 0,
        notes: "",
      });
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not record snapshot");
    }
  };

  const ingredientNameById = new Map(ingredients.data?.items.map((i) => [i.id, i.name]) ?? []);
  const locationNameById = new Map(locations.data?.items.map((l) => [l.id, l.name]) ?? []);

  const columns = [
    columnHelper.accessor("snapshot_date", {
      header: "Date",
      cell: (c) => formatDate(c.getValue()),
    }),
    columnHelper.accessor("location_id", {
      header: "Location",
      cell: (c) => locationNameById.get(c.getValue()) ?? c.getValue().slice(0, 8),
    }),
    columnHelper.accessor("ingredient_id", {
      header: "Ingredient",
      cell: (c) => ingredientNameById.get(c.getValue()) ?? c.getValue().slice(0, 8),
    }),
    columnHelper.accessor("quantity_on_hand", {
      header: "Quantity",
      cell: (c) => formatNumber(c.getValue(), 2),
    }),
    columnHelper.accessor("unit", { header: "Unit" }),
    columnHelper.accessor("notes", {
      header: "Notes",
      cell: (c) => c.getValue() ?? "—",
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory"
        description="Latest snapshots per ingredient. The ordering engine subtracts these from forecast demand."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New snapshot
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Record inventory snapshot</DialogTitle>
                <DialogDescription>
                  One snapshot per (location, ingredient, date). Newer dates overwrite older.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <div className="space-y-2">
                  <Label>Location</Label>
                  <Select onValueChange={(v) => form.setValue("location_id", v)}>
                    <SelectTrigger>
                      <SelectValue placeholder="Select location" />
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
                  <Label>Ingredient</Label>
                  <Select onValueChange={(v) => form.setValue("ingredient_id", v)}>
                    <SelectTrigger>
                      <SelectValue placeholder="Select ingredient" />
                    </SelectTrigger>
                    <SelectContent>
                      {ingredients.data?.items.map((i) => (
                        <SelectItem key={i.id} value={i.id}>
                          {i.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-2">
                    <Label htmlFor="snapshot_date">Date</Label>
                    <Input id="snapshot_date" type="date" {...form.register("snapshot_date")} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="quantity_on_hand">Quantity</Label>
                    <Input
                      id="quantity_on_hand"
                      type="number"
                      step="0.01"
                      {...form.register("quantity_on_hand")}
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="unit">Unit</Label>
                  <Input id="unit" {...form.register("unit")} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="notes">Notes</Label>
                  <Input id="notes" {...form.register("notes")} />
                </div>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={create.isPending}>
                    {create.isPending ? "Saving…" : "Save snapshot"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Card>
        <CardHeader className="flex flex-row items-end justify-between space-y-0">
          <div>
            <CardTitle>Snapshots</CardTitle>
            <CardDescription>Filter by location to narrow the view.</CardDescription>
          </div>
          <Select value={locationFilter} onValueChange={setLocationFilter}>
            <SelectTrigger className="h-8 w-56">
              <SelectValue placeholder="All locations" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All locations</SelectItem>
              {locations.data?.items.map((l) => (
                <SelectItem key={l.id} value={l.id}>
                  {l.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardHeader>
        <CardContent>
          {inventory.isError ? (
            <ErrorState error={inventory.error} onRetry={() => inventory.refetch()} />
          ) : !inventory.isLoading && inventory.data?.items.length === 0 ? (
            <EmptyState
              icon={Boxes}
              title="No inventory snapshots"
              description="Record the first snapshot so the ordering engine can compute net need."
              action={
                <Button onClick={() => setOpen(true)}>
                  <Plus className="h-4 w-4" /> New snapshot
                </Button>
              }
            />
          ) : (
            <DataTable
              columns={columns}
              data={inventory.data?.items}
              isLoading={inventory.isLoading}
              emptyMessage="No snapshots."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
