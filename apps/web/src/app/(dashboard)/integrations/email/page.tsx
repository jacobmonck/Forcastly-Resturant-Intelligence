"use client";

import { createColumnHelper } from "@tanstack/react-table";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { DataTable } from "@/components/tables/data-table";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import { useEmailMessages, useEmailStatus } from "@/features/integrations/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatRelative } from "@/lib/formatters";
import type { EmailMessage } from "@/types/api";

const cols = createColumnHelper<EmailMessage>();

export default function EmailIntegrationPage() {
  const businessId = useActiveBusinessId();
  const status = useEmailStatus(businessId);
  const messages = useEmailMessages(businessId, { page_size: 50 });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Email integration" />
        <NoBusinessState />
      </div>
    );
  }

  const columns = [
    cols.accessor("status", {
      header: "Status",
      cell: (c) => <StatusBadge status={c.getValue()} />,
    }),
    cols.accessor("to_address", { header: "To" }),
    cols.accessor("subject", { header: "Subject" }),
    cols.accessor("provider", { header: "Provider" }),
    cols.accessor("sent_at", {
      header: "Sent",
      cell: (c) => (c.getValue() ? formatRelative(c.getValue() as string) : "—"),
    }),
    cols.accessor("error_message", {
      header: "Error",
      cell: (c) => c.getValue() ?? "—",
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Email integration"
        description="Supplier order delivery uses the configured provider (Resend, Postmark, or fake in dev)."
      />

      <Card>
        <CardHeader>
          <CardTitle>Provider</CardTitle>
          <CardDescription>
            Configured via <code>EMAIL_PROVIDER</code> on the API.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex items-center gap-3">
          <Badge>{status.data?.provider ?? "—"}</Badge>
          {status.data?.is_configured ? (
            <Badge variant="success">configured</Badge>
          ) : (
            <Badge variant="warning">missing key</Badge>
          )}
          {status.data?.from_address && (
            <span className="text-sm text-muted-foreground">from {status.data.from_address}</span>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent messages</CardTitle>
          <CardDescription>
            Includes supplier-order emails sent through the dashboard.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {messages.isError ? (
            <ErrorState error={messages.error} onRetry={() => messages.refetch()} />
          ) : (
            <DataTable
              columns={columns}
              data={messages.data?.items}
              isLoading={messages.isLoading}
              emptyMessage="No emails sent yet."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
