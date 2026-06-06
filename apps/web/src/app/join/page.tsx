"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";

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
import { ErrorState } from "@/components/error-states/error-state";
import { membersApi } from "@/features/members/api";
import { useAuth } from "@/lib/auth/use-auth";
import { useActiveBusinessStore } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDateTime } from "@/lib/formatters";
import type { InvitePreview } from "@/types/api";

/**
 * Invite-redemption landing page. Lives outside the dashboard layout so
 * signed-out users can land here from an invite link, redirect to sign-up
 * with the code pre-filled, then bounce back signed in.
 */
export default function JoinPage() {
  return (
    <div className="grid min-h-screen place-items-center bg-muted/30 px-4">
      <div className="w-full max-w-md">
        <Suspense fallback={<Card><CardContent className="py-10 text-center text-sm text-muted-foreground">Loading…</CardContent></Card>}>
          <JoinPageInner />
        </Suspense>
      </div>
    </div>
  );
}

function JoinPageInner() {
  const router = useRouter();
  const search = useSearchParams();
  const initialCode = search.get("code") ?? "";
  const { session, loading } = useAuth();
  const setActiveBusinessId = useActiveBusinessStore((s) => s.setActiveBusinessId);

  const [code, setCode] = useState(initialCode);
  const [preview, setPreview] = useState<InvitePreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [redeeming, setRedeeming] = useState(false);

  const fetchPreview = useCallback(
    async (codeValue: string) => {
      const trimmed = codeValue.trim();
      if (!trimmed) {
        setPreview(null);
        setPreviewError(null);
        return;
      }
      setPreviewing(true);
      setPreviewError(null);
      try {
        const p = await membersApi.previewInvite(trimmed);
        setPreview(p);
      } catch (e) {
        setPreview(null);
        setPreviewError(
          e instanceof ApiError ? e.message : "Could not look up this code.",
        );
      } finally {
        setPreviewing(false);
      }
    },
    [],
  );

  // Auto-preview once auth has settled and we have a code in the URL.
  useEffect(() => {
    if (loading || !session || !initialCode) return;
    void fetchPreview(initialCode);
  }, [loading, session, initialCode, fetchPreview]);

  if (loading) {
    return (
      <Card>
        <CardContent className="py-10 text-center text-sm text-muted-foreground">
          Loading…
        </CardContent>
      </Card>
    );
  }

  // Signed-out users get bounced to sign-up with the code pre-filled.
  // Sign-up redeems the invite atomically as part of registration.
  if (!session) {
    const signUpHref = code
      ? `/sign-up?invite=${encodeURIComponent(code)}`
      : "/sign-up";
    return (
      <Card>
        <CardHeader>
          <CardTitle>Join a business</CardTitle>
          <CardDescription>
            You need an account to redeem an invite code.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="code">Invite code</Label>
            <Input
              id="code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="Paste the code from your inviter"
            />
          </div>
          <div className="flex flex-col gap-2">
            <Button asChild>
              <Link href={signUpHref}>Create account &amp; redeem</Link>
            </Button>
            <Button asChild variant="outline">
              <Link
                href={`/sign-in?next=${encodeURIComponent(`/join?code=${code}`)}`}
              >
                I already have an account
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  const onRedeem = async () => {
    if (!preview) return;
    setRedeeming(true);
    try {
      const membership = await membersApi.redeemInvite(code.trim());
      toast.success(`Joined ${preview.business_name} as ${preview.role}.`);
      setActiveBusinessId(membership.business_id);
      router.replace("/dashboard");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not redeem invite");
    } finally {
      setRedeeming(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Join a business</CardTitle>
        <CardDescription>
          Paste your invite code below to add this business to your account.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="code">Invite code</Label>
          <div className="flex gap-2">
            <Input
              id="code"
              value={code}
              onChange={(e) => {
                setCode(e.target.value);
                setPreview(null);
                setPreviewError(null);
              }}
            />
            <Button
              type="button"
              variant="outline"
              onClick={() => fetchPreview(code)}
              disabled={previewing || !code.trim()}
            >
              {previewing ? <Loader2 className="h-4 w-4 animate-spin" /> : "Look up"}
            </Button>
          </div>
        </div>
        {previewError && (
          <ErrorState
            error={new Error(previewError)}
            onRetry={() => fetchPreview(code)}
          />
        )}
        {preview && (
          <div className="space-y-3 rounded-md border p-3">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-sm font-medium">{preview.business_name}</span>
              <Badge variant="secondary">{preview.role}</Badge>
            </div>
            <p className="text-xs text-muted-foreground">
              Expires {formatDateTime(preview.expires_at)}
            </p>
            <Button onClick={onRedeem} disabled={redeeming} className="w-full">
              {redeeming ? "Joining…" : `Join ${preview.business_name}`}
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
