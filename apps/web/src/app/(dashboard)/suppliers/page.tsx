"use client";

import { useMemo, useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Plus, Truck } from "lucide-react";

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
import { Badge } from "@/components/ui/badge";
import {
  useAddSupplierItem,
  useCreateSupplier,
  useSupplierItems,
  useSuppliers,
} from "@/features/suppliers/hooks";
import { useIngredients } from "@/features/recipes/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatCurrency } from "@/lib/formatters";
import type { Supplier, SupplierItem } from "@/types/api";

const supplierSchema = z.object({
  name: z.string().min(1),
  email: z.string().email().optional().or(z.literal("")),
  phone: z.string().optional(),
  contact_name: z.string().optional(),
  order_lead_days: z.coerce.number().int().nonnegative().default(1),
});
type SupplierForm = z.infer<typeof supplierSchema>;

const supplierItemSchema = z.object({
  ingredient_id: z.string().min(1),
  supplier_sku: z.string().optional(),
  case_size: z.coerce.number().positive(),
  case_unit: z.string().min(1),
  price_per_case: z.coerce.number().nonnegative().optional().or(z.literal("")),
  min_order_cases: z.coerce.number().int().positive().default(1),
  is_preferred: z.boolean().default(false),
});
type SupplierItemForm = z.infer<typeof supplierItemSchema>;

const supplierCols = createColumnHelper<Supplier>();
const supplierItemCols = createColumnHelper<SupplierItem>();

export default function SuppliersPage() {
  const businessId = useActiveBusinessId();
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedSupplierId, setSelectedSupplierId] = useState<string | null>(null);
  const [addItemOpen, setAddItemOpen] = useState(false);

  const suppliers = useSuppliers(businessId, { page_size: 100 });
  const ingredients = useIngredients(businessId, { page_size: 500 });
  const supplierItems = useSupplierItems(businessId, selectedSupplierId, { page_size: 200 });
  const createSupplier = useCreateSupplier(businessId ?? "");
  const addSupplierItem = useAddSupplierItem(businessId ?? "", selectedSupplierId ?? "");

  const supplierForm = useForm<SupplierForm>({
    resolver: zodResolver(supplierSchema),
    defaultValues: { name: "", order_lead_days: 1 },
  });
  const supplierItemForm = useForm<SupplierItemForm>({
    resolver: zodResolver(supplierItemSchema),
    defaultValues: {
      case_size: 1,
      case_unit: "kg",
      min_order_cases: 1,
      is_preferred: false,
      ingredient_id: "",
    },
  });

  const activeSupplier = useMemo(
    () => suppliers.data?.items.find((s) => s.id === selectedSupplierId),
    [suppliers.data, selectedSupplierId],
  );

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Suppliers" />
        <NoBusinessState />
      </div>
    );
  }

  const onCreateSupplier = async (v: SupplierForm) => {
    try {
      await createSupplier.mutateAsync({
        name: v.name,
        email: v.email || null,
        phone: v.phone || null,
        contact_name: v.contact_name || null,
        order_lead_days: v.order_lead_days,
      });
      toast.success("Supplier created");
      supplierForm.reset({ name: "", order_lead_days: 1 });
      setCreateOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not create supplier");
    }
  };

  const onAddSupplierItem = async (v: SupplierItemForm) => {
    try {
      await addSupplierItem.mutateAsync({
        ingredient_id: v.ingredient_id,
        supplier_sku: v.supplier_sku || null,
        case_size: v.case_size,
        case_unit: v.case_unit,
        price_per_case: typeof v.price_per_case === "number" ? v.price_per_case : null,
        min_order_cases: v.min_order_cases,
        is_preferred: v.is_preferred,
      });
      toast.success("Supplier item added");
      supplierItemForm.reset({
        case_size: 1,
        case_unit: "kg",
        min_order_cases: 1,
        is_preferred: false,
        ingredient_id: "",
      });
      setAddItemOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not add supplier item");
    }
  };

  const supplierColumns = [
    supplierCols.accessor("name", {
      header: "Name",
      cell: (c) => <span className="font-medium">{c.getValue()}</span>,
    }),
    supplierCols.accessor("contact_name", {
      header: "Contact",
      cell: (c) => c.getValue() ?? "—",
    }),
    supplierCols.accessor("email", {
      header: "Email",
      cell: (c) => c.getValue() ?? "—",
    }),
    supplierCols.accessor("order_lead_days", { header: "Lead (days)" }),
    supplierCols.accessor("is_active", {
      header: "Status",
      cell: (c) =>
        c.getValue() ? <Badge variant="success">active</Badge> : <Badge variant="outline">inactive</Badge>,
    }),
    supplierCols.display({
      id: "actions",
      header: "",
      cell: (c) => (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setSelectedSupplierId(c.row.original.id)}
        >
          View items
        </Button>
      ),
    }),
  ];

  const supplierItemColumns = [
    supplierItemCols.accessor("ingredient_id", {
      header: "Ingredient",
      cell: (c) =>
        ingredients.data?.items.find((i) => i.id === c.getValue())?.name ??
        c.getValue().slice(0, 8),
    }),
    supplierItemCols.accessor("supplier_sku", {
      header: "Supplier SKU",
      cell: (c) => c.getValue() ?? "—",
    }),
    supplierItemCols.accessor("case_size", {
      header: "Case",
      cell: (c) => `${c.getValue()} ${c.row.original.case_unit}`,
    }),
    supplierItemCols.accessor("price_per_case", {
      header: "Price/case",
      cell: (c) => formatCurrency(c.getValue() ?? null),
    }),
    supplierItemCols.accessor("min_order_cases", { header: "Min cases" }),
    supplierItemCols.accessor("is_preferred", {
      header: "Preferred",
      cell: (c) =>
        c.getValue() ? <Badge variant="success">yes</Badge> : <Badge variant="outline">no</Badge>,
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Suppliers"
        description="Suppliers and the SKUs they offer per ingredient. Pricing and case sizes drive the ordering engine."
        actions={
          <Dialog open={createOpen} onOpenChange={setCreateOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New supplier
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create supplier</DialogTitle>
                <DialogDescription>
                  You&apos;ll add ingredient pricing after saving.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={supplierForm.handleSubmit(onCreateSupplier)} className="space-y-4">
                <div className="space-y-2">
                  <Label>Name</Label>
                  <Input {...supplierForm.register("name")} />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-2">
                    <Label>Contact name</Label>
                    <Input {...supplierForm.register("contact_name")} />
                  </div>
                  <div className="space-y-2">
                    <Label>Email</Label>
                    <Input type="email" {...supplierForm.register("email")} />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-2">
                    <Label>Phone</Label>
                    <Input {...supplierForm.register("phone")} />
                  </div>
                  <div className="space-y-2">
                    <Label>Lead (days)</Label>
                    <Input type="number" {...supplierForm.register("order_lead_days")} />
                  </div>
                </div>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={createSupplier.isPending}>
                    {createSupplier.isPending ? "Saving…" : "Save supplier"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Suppliers</CardTitle>
          <CardDescription>Select a row to view its catalog.</CardDescription>
        </CardHeader>
        <CardContent>
          {suppliers.isError ? (
            <ErrorState error={suppliers.error} onRetry={() => suppliers.refetch()} />
          ) : !suppliers.isLoading && suppliers.data?.items.length === 0 ? (
            <EmptyState
              icon={Truck}
              title="No suppliers yet"
              description="Add the first supplier so the ordering engine has somewhere to route demand."
              action={
                <Button onClick={() => setCreateOpen(true)}>
                  <Plus className="h-4 w-4" /> New supplier
                </Button>
              }
            />
          ) : (
            <DataTable
              columns={supplierColumns}
              data={suppliers.data?.items}
              isLoading={suppliers.isLoading}
              emptyMessage="No suppliers."
            />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Catalog</CardTitle>
            <CardDescription>
              {activeSupplier
                ? `Items offered by ${activeSupplier.name}.`
                : "Pick a supplier above to see their catalog."}
            </CardDescription>
          </div>
          {activeSupplier && (
            <Dialog open={addItemOpen} onOpenChange={setAddItemOpen}>
              <DialogTrigger asChild>
                <Button>
                  <Plus className="h-4 w-4" /> Add supplier item
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Add catalog item</DialogTitle>
                </DialogHeader>
                <form
                  onSubmit={supplierItemForm.handleSubmit(onAddSupplierItem)}
                  className="space-y-4"
                >
                  <div className="space-y-2">
                    <Label>Ingredient</Label>
                    <Select
                      onValueChange={(v) => supplierItemForm.setValue("ingredient_id", v)}
                    >
                      <SelectTrigger>
                        <SelectValue placeholder="Pick ingredient" />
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
                      <Label>Supplier SKU</Label>
                      <Input {...supplierItemForm.register("supplier_sku")} />
                    </div>
                    <div className="space-y-2">
                      <Label>Case size</Label>
                      <Input
                        type="number"
                        step="0.01"
                        {...supplierItemForm.register("case_size")}
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-2">
                      <Label>Case unit</Label>
                      <Input {...supplierItemForm.register("case_unit")} />
                    </div>
                    <div className="space-y-2">
                      <Label>Price / case</Label>
                      <Input
                        type="number"
                        step="0.01"
                        {...supplierItemForm.register("price_per_case")}
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-2">
                      <Label>Min cases per order</Label>
                      <Input
                        type="number"
                        {...supplierItemForm.register("min_order_cases")}
                      />
                    </div>
                    <label className="flex items-center gap-2 self-end pb-2 text-sm">
                      <input
                        type="checkbox"
                        {...supplierItemForm.register("is_preferred")}
                        className="h-4 w-4 rounded border-input"
                      />
                      Preferred
                    </label>
                  </div>
                  <DialogFooter>
                    <DialogClose asChild>
                      <Button type="button" variant="outline">
                        Cancel
                      </Button>
                    </DialogClose>
                    <Button type="submit" disabled={addSupplierItem.isPending}>
                      {addSupplierItem.isPending ? "Saving…" : "Save"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          )}
        </CardHeader>
        <CardContent>
          {!activeSupplier ? (
            <p className="text-sm text-muted-foreground">No supplier selected.</p>
          ) : supplierItems.isError ? (
            <ErrorState error={supplierItems.error} onRetry={() => supplierItems.refetch()} />
          ) : (
            <DataTable
              columns={supplierItemColumns}
              data={supplierItems.data?.items}
              isLoading={supplierItems.isLoading}
              emptyMessage="No catalog items yet."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
