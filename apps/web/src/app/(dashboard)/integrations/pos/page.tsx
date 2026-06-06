"use client";

import { useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Loader2, Plug } from "lucide-react";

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
import { Badge } from "@/components/ui/badge";
import { DataTable } from "@/components/tables/data-table";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import {
  useConnectSquare,
  usePosConnections,
  usePosSyncRuns,
  useTriggerSquareSync,
} from "@/features/integrations/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDateTime, formatRelative } from "@/lib/formatters";
import type { POSConnection, POSSyncRun } from "@/types/api";

const schema = z.object({ access_token: z.string().min(1, "Required") });
type FormValues = z.infer<typeof schema>;

const connCols = createColumnHelper<POSConnection>();
const runCols = createColumnHelper<POSSyncRun>();

export default function POSIntegrationPage() {
  const businessId = useActiveBusinessId();
  const [open, setOpen] = useState(false);
  const [syncConnectionId, setSyncConnectionId] = useState<string>("");
  const [syncType, setSyncType] = useState<string>("orders");

  const connections = usePosConnections(businessId);
  const runs = usePosSyncRuns(businessId, { page_size: 50 });
  const connect = useConnectSquare(businessId ?? "");
  const sync = useTriggerSquareSync(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { access_token: "" },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="POS integration" />
        <NoBusinessState />
      </div>
    );
  }

  const onConnect = async (v: FormValues) => {
    try {
      await connect.mutateAsync(v.access_token);
      toast.success("Square connected");
      form.reset({ access_token: "" });
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not connect");
    }
  };

  const onSync = async () => {
    if (!syncConnectionId) {
      toast.error("Pick a connection.");
      return;
    }
    try {
      const res = await sync.mutateAsync({ connectionId: syncConnectionId, syncType });
      toast.success(`Sync ${res.status} — ${res.records_fetched} fetched`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Sync failed");
    }
  };

  const connColumns = [
    connCols.accessor("provider", { header: "Provider" }),
    connCols.accessor("environment", { header: "Env" }),
    connCols.accessor("is_active", {
      header: "Status",
      cell: (c) =>
        c.getValue() ? <Badge variant="success">active</Badge> : <Badge>inactive</Badge>,
    }),
    connCols.accessor("last_sync_at", {
      header: "Last sync",
      cell: (c) => (c.getValue() ? formatRelative(c.getValue() as string) : "never"),
    }),
  ];

  const runColumns = [
    runCols.accessor("sync_type", { header: "Type" }),
    runCols.accessor("status", {
      header: "Status",
      cell: (c) => <StatusBadge status={c.getValue()} />,
    }),
    runCols.accessor("records_fetched", { header: "Fetched" }),
    runCols.accessor("records_created", { header: "Created" }),
    runCols.accessor("records_updated", { header: "Updated" }),
    runCols.accessor("started_at", {
      header: "Started",
      cell: (c) => formatDateTime(c.getValue()),
    }),
    runCols.accessor("error_message", {
      header: "Error",
      cell: (c) => c.getValue() ?? "—",
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="POS integration"
        description="Connect Square and sync orders, items, and locations. Past sync runs are logged below."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>Connect Square</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Connect Square</DialogTitle>
                <DialogDescription>
                  Paste an access token. Tokens are stored encrypted on the API server.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={form.handleSubmit(onConnect)} className="space-y-4">
                <div className="space-y-2">
                  <Label>Access token</Label>
                  <Input type="password" {...form.register("access_token")} />
                  {form.formState.errors.access_token && (
                    <p className="text-xs text-destructive">
                      {form.formState.errors.access_token.message}
                    </p>
                  )}
                </div>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </DialogClose>
                  <Button type="submit" disabled={connect.isPending}>
                    {connect.isPending ? "Connecting…" : "Connect"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Connections</CardTitle>
          <CardDescription>One active connection per provider, per business.</CardDescription>
        </CardHeader>
        <CardContent>
          {connections.isError ? (
            <ErrorState error={connections.error} onRetry={() => connections.refetch()} />
          ) : !connections.isLoading && connections.data?.items.length === 0 ? (
            <EmptyState
              icon={Plug}
              title="No POS connections"
              description="Connect Square to start syncing orders, items, and locations."
              action={<Button onClick={() => setOpen(true)}>Connect Square</Button>}
            />
          ) : (
            <DataTable
              columns={connColumns}
              data={connections.data?.items}
              isLoading={connections.isLoading}
              emptyMessage="No connections."
            />
          )}
        </CardContent>
      </Card>

      {(connections.data?.items.length ?? 0) > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Trigger sync</CardTitle>
            <CardDescription>Manual sync over a specific connection and resource.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid gap-3 md:grid-cols-3">
              <div className="space-y-2">
                <Label>Connection</Label>
                <Select value={syncConnectionId} onValueChange={setSyncConnectionId}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select connection" />
                  </SelectTrigger>
                  <SelectContent>
                    {connections.data?.items.map((c) => (
                      <SelectItem key={c.id} value={c.id}>
                        {c.provider} · {c.environment}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label>Type</Label>
                <Select value={syncType} onValueChange={setSyncType}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="orders">Orders</SelectItem>
                    <SelectItem value="items">Items</SelectItem>
                    <SelectItem value="locations">Locations</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="flex items-end">
                <Button onClick={onSync} disabled={sync.isPending}>
                  {sync.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                  Sync now
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Sync runs</CardTitle>
          <CardDescription>Most recent runs first.</CardDescription>
        </CardHeader>
        <CardContent>
          {runs.isError ? (
            <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
          ) : (
            <DataTable
              columns={runColumns}
              data={runs.data?.items}
              isLoading={runs.isLoading}
              emptyMessage="No sync runs yet."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
