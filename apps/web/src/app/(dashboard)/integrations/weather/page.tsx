"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { useWeatherStatus } from "@/features/weather/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatDate } from "@/lib/formatters";

export default function WeatherIntegrationPage() {
  const businessId = useActiveBusinessId();
  const status = useWeatherStatus(businessId);

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Weather integration" />
        <NoBusinessState />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Weather integration"
        description="Open-Meteo provides historical and forecast covariates. Configure sync per location from the Weather page."
        actions={
          <Button asChild>
            <Link href="/weather">Open weather page</Link>
          </Button>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Provider</CardTitle>
          <CardDescription>Open-Meteo (no API key required).</CardDescription>
        </CardHeader>
        <CardContent>
          <Badge variant="success">configured</Badge>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Per-location coverage</CardTitle>
          <CardDescription>Weather kinds present per active location.</CardDescription>
        </CardHeader>
        <CardContent>
          {status.isError ? (
            <ErrorState error={status.error} onRetry={() => status.refetch()} />
          ) : status.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : status.data?.locations.length === 0 ? (
            <p className="text-sm text-muted-foreground">No locations yet.</p>
          ) : (
            <ul className="space-y-2">
              {status.data?.locations.map((l) => (
                <li key={l.location_id} className="rounded border p-3 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{l.location_name}</span>
                    {l.has_coordinates ? (
                      <Badge variant="success">geo-ok</Badge>
                    ) : (
                      <Badge variant="warning">missing coords</Badge>
                    )}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {l.observation_count} observations
                    {l.earliest_weather_date && l.latest_weather_date
                      ? ` · ${formatDate(l.earliest_weather_date)} → ${formatDate(l.latest_weather_date)}`
                      : ""}
                  </p>
                  {l.missing_kinds.length > 0 && (
                    <p className="mt-1 text-xs text-warning">
                      Missing kinds: {l.missing_kinds.join(", ")}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
