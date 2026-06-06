"use client";

import { use } from "react";
import Link from "next/link";
import { ArrowLeft, Check, Loader2, Mail } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusBadge } from "@/components/status-badge";
import {
  useApproveSupplierOrder,
  useOrderRecommendation,
  useSendSupplierOrderEmail,
} from "@/features/ordering/hooks";
import { useSuppliers } from "@/features/suppliers/hooks";
import { useIngredients } from "@/features/recipes/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatCurrency, formatDate, formatRelative } from "@/lib/formatters";

interface PageProps {
  params: Promise<{ recommendationId: string }>;
}

export default function RecommendationDetailPage({ params }: PageProps) {
  const { recommendationId } = use(params);
  const businessId = useActiveBusinessId();

  const rec = useOrderRecommendation(businessId, recommendationId);
  const suppliers = useSuppliers(businessId, { page_size: 200 });
  const ingredients = useIngredients(businessId, { page_size: 500 });
  const approve = useApproveSupplierOrder(businessId ?? "");
  const sendEmail = useSendSupplierOrderEmail(businessId ?? "");

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Recommendation" />
        <NoBusinessState />
      </div>
    );
  }

  const supplierNameById = new Map(suppliers.data?.items.map((s) => [s.id, s.name]) ?? []);
  const ingredientNameById = new Map(
    ingredients.data?.items.map((i) => [i.id, i.name]) ?? [],
  );

  const onApprove = async (supplierOrderId: string) => {
    try {
      await approve.mutateAsync(supplierOrderId);
      toast.success("Order approved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not approve");
    }
  };

  const onSendEmail = async (supplierOrderId: string) => {
    try {
      const res = await sendEmail.mutateAsync(supplierOrderId);
      toast.success(`Email ${res.status}`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not send email");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Recommendation ${recommendationId.slice(0, 8)}`}
        description="Per-supplier order groups generated from the forecast + recipes + inventory."
      />

      {rec.isError ? (
        <div className="space-y-3">
          <ErrorState error={rec.error} onRetry={() => rec.refetch()} />
          <Button variant="outline" size="sm" asChild>
            <Link href="/ordering">
              <ArrowLeft className="mr-2 h-4 w-4" />
              Back to recommendations
            </Link>
          </Button>
        </div>
      ) : rec.isLoading || !rec.data ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            Loading recommendation…
          </CardContent>
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Metadata</CardTitle>
                <CardDescription>
                  Generated from forecast {rec.data.forecast_job_id.slice(0, 8)}
                </CardDescription>
              </div>
              <StatusBadge status={rec.data.status} />
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Recommendation date" value={formatDate(rec.data.recommendation_date)} />
              <Stat
                label="Delivery date"
                value={rec.data.delivery_date ? formatDate(rec.data.delivery_date) : "—"}
              />
              <Stat label="Location" value={rec.data.location_id.slice(0, 8)} />
              <Stat label="Created" value={formatRelative(rec.data.created_at)} />
            </CardContent>
          </Card>

          {rec.data.supplier_orders.length === 0 ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted-foreground">
                No supplier orders generated — demand may already be covered by inventory.
              </CardContent>
            </Card>
          ) : (
            rec.data.supplier_orders.map((order) => (
              <Card key={order.id}>
                <CardHeader className="flex flex-row items-start justify-between gap-2 space-y-0">
                  <div>
                    <CardTitle className="text-base">
                      {supplierNameById.get(order.supplier_id) ?? order.supplier_id.slice(0, 8)}
                    </CardTitle>
                    <CardDescription>
                      Order {order.id.slice(0, 8)} ·{" "}
                      {order.total_amount != null ? formatCurrency(order.total_amount) : "—"}
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={order.status} />
                    {order.status === "draft" && (
                      <Button
                        size="sm"
                        onClick={() => onApprove(order.id)}
                        disabled={approve.isPending}
                      >
                        {approve.isPending ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Check className="h-4 w-4" />
                        )}
                        Approve
                      </Button>
                    )}
                    {order.status === "approved" && (
                      <Button
                        size="sm"
                        onClick={() => onSendEmail(order.id)}
                        disabled={sendEmail.isPending}
                      >
                        {sendEmail.isPending ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Mail className="h-4 w-4" />
                        )}
                        Send email
                      </Button>
                    )}
                    {order.status === "sent" && (
                      <Badge variant="success">sent {formatRelative(order.email_sent_at)}</Badge>
                    )}
                  </div>
                </CardHeader>
                <CardContent>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Ingredient</TableHead>
                        <TableHead>Cases</TableHead>
                        <TableHead>Case size</TableHead>
                        <TableHead>Total units</TableHead>
                        <TableHead>Price/case</TableHead>
                        <TableHead>Line total</TableHead>
                        <TableHead>Reason</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {order.lines.map((line) => (
                        <TableRow key={line.id}>
                          <TableCell>
                            {ingredientNameById.get(line.ingredient_id) ??
                              line.ingredient_id.slice(0, 8)}
                          </TableCell>
                          <TableCell>{line.cases_to_order}</TableCell>
                          <TableCell>
                            {line.case_size} {line.case_unit}
                          </TableCell>
                          <TableCell>{line.total_units}</TableCell>
                          <TableCell>{formatCurrency(line.price_per_case ?? null)}</TableCell>
                          <TableCell>{formatCurrency(line.line_total ?? null)}</TableCell>
                          <TableCell className="max-w-md text-xs text-muted-foreground">
                            {line.reason ?? "—"}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </CardContent>
              </Card>
            ))
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="text-sm font-medium">{value}</p>
    </div>
  );
}
