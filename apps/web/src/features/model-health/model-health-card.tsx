"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useModelHealth, type ModelHealthStatus } from "./hooks";

const STATUS_META: Record<
  ModelHealthStatus,
  {
    label: string;
    variant: "default" | "secondary" | "destructive" | "success" | "warning" | "info" | "outline";
  }
> = {
  healthy: { label: "Healthy", variant: "success" },
  cold_start: { label: "No model yet", variant: "secondary" },
  retraining_queued: { label: "Retraining queued", variant: "warning" },
  falling_back_to_baseline: { label: "Falling back to baseline", variant: "warning" },
  retraining_failed: { label: "Retraining failed", variant: "destructive" },
  no_live_data: { label: "Awaiting live data", variant: "secondary" },
};

function formatPct(v: number | null): string {
  return v == null ? "—" : `${(v * 100).toFixed(1)}%`;
}

export function ModelHealthCard({ businessId }: { businessId: string }) {
  const { data, isLoading, isError } = useModelHealth(businessId);

  if (isLoading) return null;

  if (isError || !data) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Model Health</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Couldn&apos;t load model status.
        </CardContent>
      </Card>
    );
  }

  const meta = STATUS_META[data.status];

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Model Health</CardTitle>
        <Badge variant={meta.variant}>{meta.label}</Badge>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        <div className="flex justify-between">
          <span className="text-muted-foreground">Active model</span>
          <span className="font-mono text-xs">{data.model_id ?? "—"}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-muted-foreground">Trained on</span>
          <span>
            {data.trained_at ? new Date(data.trained_at).toLocaleDateString() : "—"}
            {data.training_start_date && data.training_end_date
              ? ` (${data.training_start_date} → ${data.training_end_date})`
              : ""}
          </span>
        </div>
        <div className="flex justify-between">
          <span className="text-muted-foreground">Live WAPE (last 14d)</span>
          <span>{formatPct(data.live_wape)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-muted-foreground">Baseline WAPE (seasonal-naive)</span>
          <span>{formatPct(data.baseline_wape)}</span>
        </div>
      </CardContent>
    </Card>
  );
}
