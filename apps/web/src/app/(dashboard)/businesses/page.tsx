"use client";

import { useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Building2, Plus } from "lucide-react";

import { Button } from "@/components/ui/button";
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
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { useBusinessesList, useCreateBusiness } from "@/features/businesses/hooks";
import { useActiveBusinessStore } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDate } from "@/lib/formatters";
import type { Business } from "@/types/api";

const VERTICAL_OPTIONS = [
  { value: "coffee", label: "Coffee" },
  { value: "smoothie", label: "Smoothie / juice bar" },
  { value: "qsr", label: "QSR / fast food" },
  { value: "bakery", label: "Bakery" },
  { value: "fine_dining", label: "Fine dining" },
  { value: "casual", label: "Casual dining" },
  { value: "other", label: "Other" },
] as const;

const createSchema = z.object({
  name: z.string().min(1, "Name is required"),
  slug: z
    .string()
    .min(1, "Slug is required")
    .regex(/^[a-z0-9-]+$/, "Use lowercase letters, numbers, and dashes"),
  timezone: z.string().min(1, "Timezone is required").default("UTC"),
  vertical: z.string().optional(),
  email: z.string().email().optional().or(z.literal("")),
  phone: z.string().optional(),
});
type CreateValues = z.infer<typeof createSchema>;

const columnHelper = createColumnHelper<Business>();

export default function BusinessesPage() {
  const [open, setOpen] = useState(false);
  const { data, isLoading, isError, error, refetch } = useBusinessesList({ page_size: 100 });
  const create = useCreateBusiness();
  const setActiveBusinessId = useActiveBusinessStore((s) => s.setActiveBusinessId);

  const form = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: { timezone: "UTC", name: "", slug: "" },
  });

  const onSubmit = async (values: CreateValues) => {
    try {
      const created = await create.mutateAsync({
        name: values.name,
        slug: values.slug,
        timezone: values.timezone || "UTC",
        vertical: values.vertical || null,
        email: values.email || null,
        phone: values.phone || null,
      });
      setActiveBusinessId(created.id);
      toast.success(`Created ${created.name}`);
      form.reset();
      setOpen(false);
    } catch (e) {
      if (e instanceof ApiError) {
        toast.error(e.message);
        if (e.code === "conflict") {
          form.setError("slug", { message: "Slug already taken" });
        }
      } else {
        toast.error("Unexpected error creating business");
      }
    }
  };

  const columns = [
    columnHelper.accessor("name", {
      header: "Name",
      cell: (info) => <span className="font-medium">{info.getValue()}</span>,
    }),
    columnHelper.accessor("slug", { header: "Slug" }),
    columnHelper.accessor("timezone", { header: "Timezone" }),
    columnHelper.accessor("vertical", {
      header: "Vertical",
      cell: (info) => {
        const v = info.getValue();
        if (!v) return <span className="text-muted-foreground">—</span>;
        const match = VERTICAL_OPTIONS.find((o) => o.value === v);
        return <Badge variant="outline">{match?.label ?? v}</Badge>;
      },
    }),
    columnHelper.accessor("is_active", {
      header: "Status",
      cell: (info) => (
        <StatusBadge status={info.getValue() ? "active" : "inactive"} />
      ),
    }),
    columnHelper.accessor("created_at", {
      header: "Created",
      cell: (info) => formatDate(info.getValue()),
    }),
    columnHelper.display({
      id: "actions",
      header: "",
      cell: (info) => (
        <Button
          variant="ghost"
          size="sm"
          onClick={(e) => {
            e.stopPropagation();
            setActiveBusinessId(info.row.original.id);
            toast.success(`Switched to ${info.row.original.name}`);
          }}
        >
          Switch
        </Button>
      ),
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Businesses"
        description="Each business is an isolated tenant. Locations, items, suppliers, and forecasts all live under a single business."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New business
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create business</DialogTitle>
                <DialogDescription>
                  Set a name, slug, and timezone. You can edit other fields later.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Name</Label>
                  <Input id="name" {...form.register("name")} />
                  {form.formState.errors.name && (
                    <p className="text-xs text-destructive">
                      {form.formState.errors.name.message}
                    </p>
                  )}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="slug">Slug</Label>
                  <Input id="slug" placeholder="acme-burgers" {...form.register("slug")} />
                  {form.formState.errors.slug && (
                    <p className="text-xs text-destructive">
                      {form.formState.errors.slug.message}
                    </p>
                  )}
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-2">
                    <Label htmlFor="timezone">Timezone</Label>
                    <Input id="timezone" {...form.register("timezone")} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="email">Email</Label>
                    <Input id="email" type="email" {...form.register("email")} />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="phone">Phone</Label>
                  <Input id="phone" {...form.register("phone")} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="vertical">Vertical</Label>
                  <Select onValueChange={(v) => form.setValue("vertical", v)}>
                    <SelectTrigger id="vertical">
                      <SelectValue placeholder="Optional — seeds engine cold-start defaults" />
                    </SelectTrigger>
                    <SelectContent>
                      {VERTICAL_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>
                          {o.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={form.formState.isSubmitting}>
                    {form.formState.isSubmitting ? "Creating…" : "Create"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>All businesses</CardTitle>
          <CardDescription>
            Switching here also updates the business switcher in the top bar.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isError ? (
            <ErrorState error={error} onRetry={() => refetch()} />
          ) : !isLoading && data?.items.length === 0 ? (
            <EmptyState
              icon={Building2}
              title="No businesses yet"
              description="Create the first business to start onboarding locations and items."
              action={
                <Button onClick={() => setOpen(true)}>
                  <Plus className="h-4 w-4" /> New business
                </Button>
              }
            />
          ) : (
            <DataTable
              columns={columns}
              data={data?.items}
              isLoading={isLoading}
              emptyMessage="No businesses found."
            />
          )}
          {data && (
            <p className="mt-2 text-xs text-muted-foreground">
              {data.total} business{data.total === 1 ? "" : "es"}
              {data.total > 0 && (
                <Badge variant="outline" className="ml-2">
                  page {data.page} of {data.pages}
                </Badge>
              )}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
