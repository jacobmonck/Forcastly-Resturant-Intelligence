"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { useBusiness, useMe, useUpdateBusiness } from "@/features/businesses/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { env } from "@/lib/env";

const schema = z.object({
  name: z.string().min(1),
  email: z.string().email().optional().or(z.literal("")),
  phone: z.string().optional(),
  timezone: z.string().min(1),
});
type FormValues = z.infer<typeof schema>;

export default function SettingsPage() {
  const businessId = useActiveBusinessId();
  const me = useMe();
  const business = useBusiness(businessId);
  const update = useUpdateBusiness(businessId ?? "");

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", timezone: "UTC" },
  });

  useEffect(() => {
    if (business.data) {
      form.reset({
        name: business.data.name,
        email: business.data.email ?? "",
        phone: business.data.phone ?? "",
        timezone: business.data.timezone,
      });
    }
  }, [business.data, form]);

  const onSubmit = async (v: FormValues) => {
    try {
      await update.mutateAsync({
        name: v.name,
        email: v.email || null,
        phone: v.phone || null,
        timezone: v.timezone,
      });
      toast.success("Business updated");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not update");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Account, active business, and environment."
      />

      <Card>
        <CardHeader>
          <CardTitle>Account</CardTitle>
          <CardDescription>Signed in via the dev auth stub.</CardDescription>
        </CardHeader>
        <CardContent>
          {me.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : me.isError ? (
            <ErrorState error={me.error} onRetry={() => me.refetch()} />
          ) : me.data ? (
            <div className="space-y-1 text-sm">
              <p>
                <strong>{me.data.user.full_name ?? "Unnamed user"}</strong>
              </p>
              <p className="text-muted-foreground">{me.data.user.email}</p>
              <p className="text-xs text-muted-foreground">
                Memberships: {me.data.memberships.length}
              </p>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Environment</CardTitle>
          <CardDescription>Build-time configuration for this deploy.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          <p>
            App env: <Badge>{env.appEnv}</Badge>
          </p>
          <p>
            API base: <code>{env.apiBaseUrl}</code>
          </p>
          <p>
            OpenAPI: <code>{env.openapiUrl}</code>
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Active business</CardTitle>
          <CardDescription>
            Edits apply to the business currently selected in the top bar.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!businessId ? (
            <NoBusinessState />
          ) : business.isError ? (
            <ErrorState error={business.error} onRetry={() => business.refetch()} />
          ) : business.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : (
            <form onSubmit={form.handleSubmit(onSubmit)} className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label>Name</Label>
                <Input {...form.register("name")} />
              </div>
              <div className="space-y-2">
                <Label>Timezone</Label>
                <Input {...form.register("timezone")} />
              </div>
              <div className="space-y-2">
                <Label>Email</Label>
                <Input type="email" {...form.register("email")} />
              </div>
              <div className="space-y-2">
                <Label>Phone</Label>
                <Input {...form.register("phone")} />
              </div>
              <div className="md:col-span-2">
                <Button type="submit" disabled={update.isPending}>
                  {update.isPending ? "Saving…" : "Save changes"}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
