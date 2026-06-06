"use client";

import Link from "next/link";
import { CloudSun, Mail, Plug } from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import {
  useEmailStatus,
  usePosConnections,
} from "@/features/integrations/hooks";
import { useWeatherStatus } from "@/features/weather/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { formatRelative } from "@/lib/formatters";

export default function IntegrationsPage() {
  const businessId = useActiveBusinessId();
  const pos = usePosConnections(businessId);
  const weather = useWeatherStatus(businessId);
  const email = useEmailStatus(businessId);

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Integrations" />
        <NoBusinessState />
      </div>
    );
  }

  const posConnected = (pos.data?.items.length ?? 0) > 0;
  const weatherCoverage =
    weather.data?.locations.filter((l) => l.observation_count > 0).length ?? 0;
  const lastPosSync = pos.data?.items
    .map((c) => c.last_sync_at)
    .filter((d): d is string => !!d)
    .sort()
    .pop();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integrations"
        description="POS, weather, and email providers. Click into each for sync controls and history."
      />

      <div className="grid gap-4 md:grid-cols-3">
        <Tile
          href="/integrations/pos"
          icon={Plug}
          title="POS"
          ok={posConnected}
          detail={
            posConnected
              ? lastPosSync
                ? `Last sync ${formatRelative(lastPosSync)}`
                : "Connected"
              : "No connections"
          }
        />
        <Tile
          href="/integrations/weather"
          icon={CloudSun}
          title="Weather"
          ok={weatherCoverage > 0}
          detail={`${weatherCoverage} location${weatherCoverage === 1 ? "" : "s"} covered`}
        />
        <Tile
          href="/integrations/email"
          icon={Mail}
          title="Email"
          ok={email.data?.is_configured ?? false}
          detail={`Provider: ${email.data?.provider ?? "—"}`}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Where things live</CardTitle>
          <CardDescription>Quick orientation for the integrations surface.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm md:grid-cols-3">
          <p>
            <strong>POS</strong>: sync orders, items, and locations from Square. Webhooks land
            at <code>/webhooks/square</code>.
          </p>
          <p>
            <strong>Weather</strong>: Open-Meteo historical + forecast covariates per location.
          </p>
          <p>
            <strong>Email</strong>: Resend or Postmark for supplier order emails. Falls back to
            a fake provider in dev.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

function Tile({
  href,
  icon: Icon,
  title,
  ok,
  detail,
}: {
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  ok: boolean;
  detail: string;
}) {
  return (
    <Link href={href} className="block">
      <Card className="transition-colors hover:bg-muted/30">
        <CardContent className="flex items-start gap-3 p-4">
          <div className="rounded-md bg-muted p-2 text-muted-foreground">
            <Icon className="h-5 w-5" />
          </div>
          <div className="flex-1">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium">{title}</span>
              <Badge variant={ok ? "success" : "warning"}>{ok ? "healthy" : "needs attention"}</Badge>
            </div>
            <p className="text-xs text-muted-foreground">{detail}</p>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
}
