"use client";

import { useState } from "react";
import { CloudSun, Loader2 } from "lucide-react";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import {
  useSyncWeatherForecast,
  useSyncWeatherHistory,
  useWeatherCovariates,
  useWeatherStatus,
} from "@/features/weather/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatDate } from "@/lib/formatters";

export default function WeatherPage() {
  const businessId = useActiveBusinessId();
  const status = useWeatherStatus(businessId);
  const [selectedLocation, setSelectedLocation] = useState<string>("");
  const [historyStart, setHistoryStart] = useState("");
  const [historyEnd, setHistoryEnd] = useState("");
  const [daysAhead, setDaysAhead] = useState(14);

  const syncHistory = useSyncWeatherHistory(businessId ?? "");
  const syncForecast = useSyncWeatherForecast(businessId ?? "");
  const covariates = useWeatherCovariates(
    businessId,
    selectedLocation ? { location_id: selectedLocation, page_size: 200 } : { page_size: 200 },
  );

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Weather" />
        <NoBusinessState />
      </div>
    );
  }

  const onSyncHistory = async () => {
    if (!selectedLocation || !historyStart || !historyEnd) {
      toast.error("Pick a location and date range.");
      return;
    }
    try {
      const res = await syncHistory.mutateAsync({
        location_id: selectedLocation,
        start_date: historyStart,
        end_date: historyEnd,
      });
      toast.success(`Upserted ${res.upserted} observations`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Sync failed");
    }
  };

  const onSyncForecast = async () => {
    if (!selectedLocation) {
      toast.error("Pick a location.");
      return;
    }
    try {
      const res = await syncForecast.mutateAsync({
        location_id: selectedLocation,
        days_ahead: daysAhead,
      });
      toast.success(`Upserted ${res.upserted} forecast observations`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Sync failed");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Weather"
        description="Open-Meteo sync controls and per-location coverage. Weather covariates feed the forecast model."
      />

      <Card>
        <CardHeader>
          <CardTitle>Sync controls</CardTitle>
          <CardDescription>Historical + future weather, per location.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {status.isError ? (
            <ErrorState error={status.error} onRetry={() => status.refetch()} />
          ) : status.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading locations…</p>
          ) : status.data?.locations.length === 0 ? (
            <EmptyState
              icon={CloudSun}
              title="No locations to sync"
              description="Add at least one location with coordinates."
            />
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="space-y-3">
                <div className="space-y-2">
                  <Label>Location</Label>
                  <Select value={selectedLocation} onValueChange={setSelectedLocation}>
                    <SelectTrigger>
                      <SelectValue placeholder="Pick a location" />
                    </SelectTrigger>
                    <SelectContent>
                      {status.data?.locations.map((l) => (
                        <SelectItem key={l.location_id} value={l.location_id}>
                          {l.location_name}
                          {!l.has_coordinates ? " (no coords)" : ""}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs font-medium uppercase text-muted-foreground">
                    Sync historical
                  </p>
                  <div className="mt-2 grid grid-cols-2 gap-2">
                    <div>
                      <Label className="text-xs">Start</Label>
                      <Input
                        type="date"
                        value={historyStart}
                        onChange={(e) => setHistoryStart(e.target.value)}
                      />
                    </div>
                    <div>
                      <Label className="text-xs">End</Label>
                      <Input
                        type="date"
                        value={historyEnd}
                        onChange={(e) => setHistoryEnd(e.target.value)}
                      />
                    </div>
                  </div>
                  <Button
                    className="mt-3"
                    size="sm"
                    onClick={onSyncHistory}
                    disabled={syncHistory.isPending}
                  >
                    {syncHistory.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                    Sync history
                  </Button>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs font-medium uppercase text-muted-foreground">
                    Sync future forecast
                  </p>
                  <div className="mt-2 flex items-center gap-2">
                    <Input
                      type="number"
                      min={1}
                      max={30}
                      value={daysAhead}
                      onChange={(e) => setDaysAhead(Number(e.target.value))}
                      className="w-24"
                    />
                    <span className="text-sm text-muted-foreground">days ahead</span>
                  </div>
                  <Button
                    className="mt-3"
                    size="sm"
                    onClick={onSyncForecast}
                    disabled={syncForecast.isPending}
                  >
                    {syncForecast.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                    Sync forecast
                  </Button>
                </div>
              </div>

              <div className="rounded-md border p-3">
                <p className="text-xs font-medium uppercase text-muted-foreground">
                  Location coverage
                </p>
                <ul className="mt-2 space-y-2">
                  {status.data?.locations.map((l) => (
                    <li
                      key={l.location_id}
                      className="rounded border p-2 text-sm"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium">{l.location_name}</span>
                        {l.has_coordinates ? (
                          <Badge variant="success">geo-ok</Badge>
                        ) : (
                          <Badge variant="warning">no coords</Badge>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {l.observation_count} observations
                        {l.earliest_weather_date && l.latest_weather_date
                          ? ` · ${l.earliest_weather_date} → ${l.latest_weather_date}`
                          : null}
                      </p>
                      {l.missing_kinds.length > 0 && (
                        <p className="mt-1 text-xs text-warning">
                          Missing: {l.missing_kinds.join(", ")}
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent covariates</CardTitle>
          <CardDescription>Latest 200 observations across all kinds.</CardDescription>
        </CardHeader>
        <CardContent>
          {covariates.isError ? (
            <ErrorState error={covariates.error} onRetry={() => covariates.refetch()} />
          ) : covariates.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : covariates.data?.items.length === 0 ? (
            <Alert>
              <AlertTitle>No covariate observations yet</AlertTitle>
              <AlertDescription>
                Run a historical sync to pull weather covariates for forecasting.
              </AlertDescription>
            </Alert>
          ) : (
            <div className="overflow-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-xs uppercase text-muted-foreground">
                    <th className="py-1">Date</th>
                    <th className="py-1">Kind</th>
                    <th className="py-1">Value</th>
                    <th className="py-1">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {covariates.data?.items.slice(0, 50).map((c) => (
                    <tr key={c.id} className="border-b last:border-0">
                      <td className="py-1.5">{formatDate(c.date)}</td>
                      <td className="py-1.5">{c.kind}</td>
                      <td className="py-1.5">
                        {c.float_value ?? c.int_value ?? c.bool_value?.toString() ?? "—"}
                      </td>
                      <td className="py-1.5 text-muted-foreground">{c.source ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
