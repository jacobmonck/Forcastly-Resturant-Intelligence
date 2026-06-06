"use client";

import { Database, Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiError } from "@/lib/api/errors";
import { formatDate, formatRelative } from "@/lib/formatters";
import type { TrainedModel, UUID } from "@/types/api";

import { useIsTrainedModelsLive, useTrainedModels, useTriggerRetrain } from "./hooks";

const MODEL_KIND_LABEL: Record<string, string> = {
  lightgbm: "LightGBM",
  chronos_lora: "Chronos LoRA",
};

export function TrainedModelsCard({ businessId }: { businessId: UUID }) {
  const models = useTrainedModels(businessId);
  const retrain = useTriggerRetrain(businessId);
  const isLive = useIsTrainedModelsLive(businessId);

  const rows = models.data ?? [];
  const active = rows.find((r) => r.is_active);
  const history = rows.filter((r) => !r.is_active);

  const handleRetrain = async () => {
    try {
      await retrain.mutateAsync("lightgbm");
      toast.success(
        "Retrain queued — the new model becomes active once the worker finishes.",
      );
    } catch (e) {
      toast.error(
        e instanceof ApiError ? e.message : "Could not queue retrain",
      );
    }
  };

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between space-y-0">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Database className="h-4 w-4 text-sky-500" />
            Per-business trained models
            {isLive && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-emerald-700">
                <span className="relative inline-flex h-1.5 w-1.5">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-75" />
                  <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
                </span>
                Training
              </span>
            )}
          </CardTitle>
          <CardDescription>
            Each retrain fits LightGBM on this business&rsquo;s full history,
            stores the bundle in object storage, and makes it the active model
            for new forecasts. Drift checks run nightly — a 20% relative WAPE
            jump auto-queues a retrain.
          </CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={handleRetrain}
          disabled={retrain.isPending}
        >
          {retrain.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Sparkles className="h-4 w-4" />
          )}
          Retrain LightGBM
        </Button>
      </CardHeader>
      <CardContent className="space-y-4">
        {models.isLoading && rows.length === 0 ? (
          <p className="text-sm text-muted-foreground">Loading registry…</p>
        ) : !active ? (
          <p className="text-sm text-muted-foreground">
            No persisted model yet — forecasts using LightGBM train on the fly.
            Click <strong>Retrain LightGBM</strong> to fit a fine-tuned bundle
            from this business&rsquo;s sales history.
          </p>
        ) : (
          <ActiveModelRow model={active} />
        )}

        {history.length > 0 && (
          <details className="group">
            <summary className="cursor-pointer select-none text-xs text-muted-foreground hover:text-foreground">
              Previous versions ({history.length})
            </summary>
            <table className="mt-2 w-full text-xs">
              <thead className="text-muted-foreground">
                <tr className="text-left">
                  <th className="font-normal">Kind</th>
                  <th className="font-normal">Trained</th>
                  <th className="font-normal">Window</th>
                  <th className="font-normal text-right">Baseline WAPE</th>
                </tr>
              </thead>
              <tbody>
                {history.map((m) => (
                  <tr key={m.id} className="border-t text-muted-foreground">
                    <td className="py-1 capitalize">
                      {MODEL_KIND_LABEL[m.model_kind] ?? m.model_kind}
                    </td>
                    <td className="py-1">{formatRelative(m.trained_at)}</td>
                    <td className="py-1">
                      {m.training_start_date && m.training_end_date
                        ? `${formatDate(m.training_start_date)} → ${formatDate(m.training_end_date)}`
                        : "—"}
                    </td>
                    <td className="py-1 text-right">
                      {m.baseline_wape != null
                        ? `${(m.baseline_wape * 100).toFixed(1)}%`
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        )}
      </CardContent>
    </Card>
  );
}

function ActiveModelRow({ model }: { model: TrainedModel }) {
  const kindLabel = MODEL_KIND_LABEL[model.model_kind] ?? model.model_kind;
  const wapePct =
    model.baseline_wape != null
      ? `${(model.baseline_wape * 100).toFixed(1)}%`
      : "—";

  return (
    <div className="rounded-md border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge>{kindLabel}</Badge>
        <Badge variant="outline">active</Badge>
        <span className="text-xs text-muted-foreground">
          Trained {formatRelative(model.trained_at)}
        </span>
      </div>
      <div className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
        <Stat
          label="Baseline WAPE"
          value={<span className="font-medium">{wapePct}</span>}
          hint="Holdout WAPE at training time. Drift checks compare recent rolling WAPE to this."
        />
        <Stat
          label="Training window"
          value={
            model.training_start_date && model.training_end_date
              ? `${formatDate(model.training_start_date)} → ${formatDate(model.training_end_date)}`
              : "—"
          }
        />
        <Stat
          label="Storage"
          value={
            <code className="text-xs break-all">
              {model.storage_uri.replace(/^s3:\/\//, "")}
            </code>
          }
        />
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  hint,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
}) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-muted-foreground">{label}</p>
      <div className="mt-0.5">{value}</div>
      {hint && <p className="mt-1 text-[11px] text-muted-foreground">{hint}</p>}
    </div>
  );
}
