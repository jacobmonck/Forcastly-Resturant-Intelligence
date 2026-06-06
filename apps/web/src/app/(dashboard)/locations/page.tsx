"use client";

import { useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { MapPin, Plus } from "lucide-react";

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
import { DataTable } from "@/components/tables/data-table";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import { useCreateLocation, useLocations } from "@/features/locations/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import type { Location } from "@/types/api";

const schema = z.object({
  name: z.string().min(1, "Name is required"),
  external_ref: z.string().optional(),
  city: z.string().optional(),
  state: z.string().optional(),
  country: z.string().min(2).max(2).default("US"),
  timezone: z.string().min(1).default("UTC"),
  latitude: z.coerce.number().min(-90).max(90).optional().or(z.literal("")),
  longitude: z.coerce.number().min(-180).max(180).optional().or(z.literal("")),
});

type FormValues = z.infer<typeof schema>;

const columnHelper = createColumnHelper<Location>();

export default function LocationsPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);
  const { data, isLoading, isError, error, refetch } = useLocations(businessId, { page_size: 100 });
  const create = useCreateLocation(businessId ?? "");
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { country: "US", timezone: "UTC", name: "" },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Locations" />
        <NoBusinessState />
      </div>
    );
  }

  const onSubmit = async (values: FormValues) => {
    try {
      await create.mutateAsync({
        name: values.name,
        external_ref: values.external_ref || null,
        city: values.city || null,
        state: values.state || null,
        country: values.country,
        timezone: values.timezone,
        latitude: typeof values.latitude === "number" ? values.latitude : null,
        longitude: typeof values.longitude === "number" ? values.longitude : null,
      });
      toast.success("Location created");
      form.reset({ country: "US", timezone: "UTC", name: "" });
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not create location");
    }
  };

  const columns = [
    columnHelper.accessor("name", {
      header: "Name",
      cell: (c) => <span className="font-medium">{c.getValue()}</span>,
    }),
    columnHelper.accessor("city", { header: "City", cell: (c) => c.getValue() ?? "—" }),
    columnHelper.accessor("state", { header: "State", cell: (c) => c.getValue() ?? "—" }),
    columnHelper.accessor("country", { header: "Country" }),
    columnHelper.accessor("timezone", { header: "Timezone" }),
    columnHelper.display({
      id: "coords",
      header: "Coords",
      cell: (c) => {
        const r = c.row.original;
        return r.latitude != null && r.longitude != null
          ? `${r.latitude.toFixed(3)}, ${r.longitude.toFixed(3)}`
          : "—";
      },
    }),
    columnHelper.accessor("external_ref", {
      header: "POS ref",
      cell: (c) => c.getValue() ?? "—",
    }),
    columnHelper.accessor("is_active", {
      header: "Status",
      cell: (c) => <StatusBadge status={c.getValue() ? "active" : "inactive"} />,
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Locations"
        description="Restaurants, stores, or virtual fulfillment endpoints belonging to the selected business."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" /> New location
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create location</DialogTitle>
                <DialogDescription>
                  Include lat/lon so we can sync weather covariates.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <Field label="Name" error={form.formState.errors.name?.message}>
                  <Input {...form.register("name")} />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="City">
                    <Input {...form.register("city")} />
                  </Field>
                  <Field label="State">
                    <Input {...form.register("state")} />
                  </Field>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Country (ISO-2)">
                    <Input {...form.register("country")} maxLength={2} />
                  </Field>
                  <Field label="Timezone">
                    <Input {...form.register("timezone")} />
                  </Field>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Latitude">
                    <Input type="number" step="0.0001" {...form.register("latitude")} />
                  </Field>
                  <Field label="Longitude">
                    <Input type="number" step="0.0001" {...form.register("longitude")} />
                  </Field>
                </div>
                <Field label="POS external ref">
                  <Input {...form.register("external_ref")} />
                </Field>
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
          <CardTitle>All locations</CardTitle>
          <CardDescription>
            Address details and POS references for each location under this business.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isError ? (
            <ErrorState error={error} onRetry={() => refetch()} />
          ) : !isLoading && data?.items.length === 0 ? (
            <EmptyState
              icon={MapPin}
              title="No locations yet"
              description="Add at least one location before creating forecasts or inventory snapshots."
              action={
                <Button onClick={() => setOpen(true)}>
                  <Plus className="h-4 w-4" /> New location
                </Button>
              }
            />
          ) : (
            <DataTable
              columns={columns}
              data={data?.items}
              isLoading={isLoading}
              emptyMessage="No locations found."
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
