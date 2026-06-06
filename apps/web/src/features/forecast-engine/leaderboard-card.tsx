"use client";

import { useState } from "react";
import { Loader2, Pin, RefreshCcw, Trophy } from "lucide-react";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ApiError } from "@/lib/api/errors";
import { formatRelative } from "@/lib/formatters";
import type { ForecastEngineChoice, UUID } from "@/types/api";

import {
  useForecastEngineLeaderboard,
  useIsLeaderboardLive,
  useSetEngineChoice,
  useTriggerEngineEvaluation,
} from "./hooks";

const ENGINE_OPTIONS = [
  { value: "chronos", label: "Chronos" },
  { value: "lightgbm", label: "LightGBM" },
  { value: "seasonal_naive", label: "Seasonal naive" },
] as const;

const BUCKET_LABELS: Record<string, { title: string; hint: string }> = {
  short: { title: "Short (≤ 7 days)", hint: "Next-week demand" },
  medium: { title: "Medium (8–14 days)", hint: "Two-week planning" },
  long: { title: "Long (15+ days)", hint: "Month-out outlook" },
};

const SOURCE_LABELS: Record<string, string> = {
  rolling_backtest: "Rolling backtest",
  cold_start_vertical: "Vertical default",
  cold_start_global: "Global default",
  manual: "Manual override",
};

export function ForecastEngineLeaderboardCard({ businessId }: { businessId: UUID }) {
  const leaderboard = useForecastEngineLeaderboard(businessId);
  const trigger = useTriggerEngineEvaluation(businessId);
  const setChoice = useSetEngineChoice(businessId);
  const isLive = useIsLeaderboardLive(businessId);

  const handleEvaluate = async () => {
    try {
      await trigger.mutateAsync();
      toast.success(
        "Engine evaluation queued — leaderboard updates once the worker finishes.",
      );
    } catch (e) {
      toast.error(
        e instanceof ApiError ? e.message : "Could not queue engine evaluation",
      );
    }
  };

  const handlePin = async (
    bucket: "short" | "medium" | "long",
    engine: string,
  ) => {
    try {
      await setChoice.mutateAsync({
        horizon_bucket: bucket,
        chosen_engine: engine,
      });
      toast.success(`Pinned ${engine.replace("_", " ")} for ${bucket} horizon.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not pin engine");
    }
  };

  const rows = leaderboard.data ?? [];
  const byBucket = new Map(rows.map((r) => [r.horizon_bucket, r]));
  const buckets = ["short", "medium", "long"] as const;

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between space-y-0">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Trophy className="h-4 w-4 text-amber-500" /> Forecast engine leaderboard
            {isLive && <LiveDot label="Evaluating" />}
          </CardTitle>
          <CardDescription>
            We race Chronos, LightGBM, and a seasonal-naive baseline against this
            business&rsquo;s last few weeks of sales. The lowest-WAPE engine wins
            each horizon and is used for new forecasts automatically. Use the
            pin to override the champion for a horizon bucket.
          </CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={handleEvaluate}
          disabled={trigger.isPending}
        >
          {trigger.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <RefreshCcw className="h-4 w-4" />
          )}
          Re-evaluate
        </Button>
      </CardHeader>
      <CardContent className="grid gap-3 md:grid-cols-3">
        {buckets.map((bucket) => {
          const row = byBucket.get(bucket);
          return (
            <BucketCard
              key={bucket}
              bucket={bucket}
              row={row}
              isLoading={leaderboard.isLoading}
              onPin={(engine) => handlePin(bucket, engine)}
              isPinning={setChoice.isPending}
            />
          );
        })}
      </CardContent>
    </Card>
  );
}

function LiveDot({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-emerald-700">
      <span className="relative inline-flex h-1.5 w-1.5">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-75" />
        <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
      </span>
      {label}
    </span>
  );
}

function BucketCard({
  bucket,
  row,
  isLoading,
  onPin,
  isPinning,
}: {
  bucket: keyof typeof BUCKET_LABELS;
  row: ForecastEngineChoice | undefined;
  isLoading: boolean;
  onPin: (engine: string) => void;
  isPinning: boolean;
}) {
  const label = BUCKET_LABELS[bucket];
  const metrics = row?.metrics_json ?? null;
  const ranked = metrics
    ? Object.entries(metrics).sort(
        ([, a], [, b]) => (a.wape ?? Infinity) - (b.wape ?? Infinity),
      )
    : [];

  const [pendingEngine, setPendingEngine] = useState<string>(
    row?.chosen_engine ?? "chronos",
  );
  const isManual = row?.source === "manual";

  return (
    <div className="rounded-md border p-3">
      <div className="flex items-baseline justify-between">
        <span className="text-sm font-medium">{label.title}</span>
        <span className="text-xs text-muted-foreground">{label.hint}</span>
      </div>

      {isLoading ? (
        <p className="mt-2 text-xs text-muted-foreground">Loading…</p>
      ) : !row ? (
        <p className="mt-2 text-xs text-muted-foreground">
          Not yet evaluated — using vertical/global default.
        </p>
      ) : (
        <>
          <div className="mt-2 flex items-center gap-2">
            <Badge
              variant={isManual ? "secondary" : "default"}
              className="capitalize"
            >
              {row.chosen_engine.replace("_", " ")}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {SOURCE_LABELS[row.source] ?? row.source}
            </span>
          </div>
          {ranked.length > 0 && (
            <table className="mt-3 w-full text-xs">
              <thead className="text-muted-foreground">
                <tr className="text-left">
                  <th className="font-normal">Engine</th>
                  <th className="font-normal text-right">WAPE</th>
                  <th className="font-normal text-right">MAE</th>
                </tr>
              </thead>
              <tbody>
                {ranked.map(([engine, m]) => (
                  <tr
                    key={engine}
                    className={
                      engine === row.chosen_engine ? "font-semibold" : "text-muted-foreground"
                    }
                  >
                    <td className="py-1 capitalize">
                      {engine.replace("_", " ")}
                    </td>
                    <td className="py-1 text-right">
                      {m.wape != null ? `${(m.wape * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-1 text-right">
                      {m.mae != null ? m.mae.toFixed(2) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="mt-2 text-[11px] text-muted-foreground">
            Evaluated {formatRelative(row.last_evaluated_at)}
          </p>
        </>
      )}

      <div className="mt-3 flex items-center gap-2 border-t pt-3">
        <Select
          value={pendingEngine}
          onValueChange={setPendingEngine}
          disabled={isPinning}
        >
          <SelectTrigger className="h-8 text-xs">
            <SelectValue placeholder="Engine" />
          </SelectTrigger>
          <SelectContent>
            {ENGINE_OPTIONS.map((opt) => (
              <SelectItem key={opt.value} value={opt.value}>
                {opt.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button
          size="sm"
          variant="outline"
          className="h-8 shrink-0"
          onClick={() => onPin(pendingEngine)}
          disabled={
            isPinning ||
            (row?.chosen_engine === pendingEngine && row?.source === "manual")
          }
        >
          {isPinning ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <Pin className="h-3 w-3" />
          )}
          Pin
        </Button>
      </div>
    </div>
  );
}
