"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import {
  CalendarClock,
  Check,
  Copy,
  Link2,
  Loader2,
  Plus,
  Trash2,
  UserPlus,
} from "lucide-react";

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
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { useMe } from "@/features/businesses/hooks";
import {
  useAddMember,
  useCreateInvite,
  useInvites,
  useMembers,
  useRemoveMember,
  useRevokeInvite,
  useUpdateMember,
} from "@/features/members/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDateTime, formatRelative } from "@/lib/formatters";
import type {
  BusinessInvite,
  CreatedInvite,
  Member,
  MemberRole,
} from "@/types/api";

const ROLE_LABEL: Record<MemberRole, string> = {
  owner: "Owner",
  admin: "Admin",
  member: "Member",
};

const ROLE_RANK: Record<MemberRole, number> = { member: 1, admin: 2, owner: 3 };

// Visual ordering for the role select — most-privileged first reads better
// when you're handing out roles than the lexical "admin, member, owner".
const ROLE_OPTIONS: MemberRole[] = ["owner", "admin", "member"];

const addMemberSchema = z.object({
  email: z.string().email(),
  role: z.enum(["owner", "admin", "member"]),
});
type AddMemberValues = z.infer<typeof addMemberSchema>;

const inviteSchema = z.object({
  role: z.enum(["owner", "admin", "member"]),
  expires_in_days: z.coerce.number().int().min(1).max(90),
  max_uses: z.coerce.number().int().min(1).max(1000),
});
type InviteValues = z.infer<typeof inviteSchema>;

export default function TeamPage() {
  const businessId = useActiveBusinessId();
  const me = useMe();
  const members = useMembers(businessId);
  const invites = useInvites(businessId);

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Team" />
        <NoBusinessState />
      </div>
    );
  }

  const myMembership = members.data?.find(
    (m) => m.user_id === me.data?.user.id,
  );
  const myRole = myMembership?.role ?? null;
  const canManage = myRole === "owner" || myRole === "admin";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Team"
        description="Members of this business and outstanding invite codes."
      />

      <MembersCard
        businessId={businessId}
        members={members.data ?? []}
        isLoading={members.isLoading}
        isError={members.isError}
        error={members.error}
        onRetry={() => members.refetch()}
        myRole={myRole}
        myUserId={me.data?.user.id ?? null}
        canManage={canManage}
      />

      {canManage && (
        <InvitesCard
          businessId={businessId}
          invites={invites.data ?? []}
          isLoading={invites.isLoading}
          isError={invites.isError}
          error={invites.error}
          onRetry={() => invites.refetch()}
          myRole={myRole}
        />
      )}
    </div>
  );
}

// ── Members ──────────────────────────────────────────────────────────────

function MembersCard({
  businessId,
  members,
  isLoading,
  isError,
  error,
  onRetry,
  myRole,
  myUserId,
  canManage,
}: {
  businessId: string;
  members: Member[];
  isLoading: boolean;
  isError: boolean;
  error: unknown;
  onRetry: () => void;
  myRole: MemberRole | null;
  myUserId: string | null;
  canManage: boolean;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between space-y-0">
        <div>
          <CardTitle>Members</CardTitle>
          <CardDescription>
            Everyone with active access to this business.
          </CardDescription>
        </div>
        {canManage && (
          <AddMemberDialog businessId={businessId} myRole={myRole} />
        )}
      </CardHeader>
      <CardContent>
        {isError ? (
          <ErrorState error={error} onRetry={onRetry} />
        ) : isLoading ? (
          <p className="text-sm text-muted-foreground">Loading members…</p>
        ) : members.length === 0 ? (
          <p className="text-sm text-muted-foreground">No members yet.</p>
        ) : (
          <ul className="divide-y">
            {members.map((m) => (
              <MemberRow
                key={m.membership_id}
                businessId={businessId}
                member={m}
                myRole={myRole}
                isSelf={m.user_id === myUserId}
                canManage={canManage}
              />
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function MemberRow({
  businessId,
  member,
  myRole,
  isSelf,
  canManage,
}: {
  businessId: string;
  member: Member;
  myRole: MemberRole | null;
  isSelf: boolean;
  canManage: boolean;
}) {
  const update = useUpdateMember(businessId);
  const remove = useRemoveMember(businessId);

  // An actor may only assign roles at or below their own rank.
  const assignableRoles: MemberRole[] = myRole
    ? ROLE_OPTIONS.filter((r) => ROLE_RANK[r] <= ROLE_RANK[myRole])
    : [];

  // Disable the role select if: not a manager, OR the target outranks me
  // (admins can't touch owners) — except I can always act on myself.
  const canEditRole =
    canManage &&
    (isSelf || (myRole !== null && ROLE_RANK[myRole] > ROLE_RANK[member.role]));

  // Self-leave is always allowed unless they're the last owner (server enforces).
  // Removing others requires manage + outranking the target.
  const canRemove =
    isSelf ||
    (canManage &&
      myRole !== null &&
      ROLE_RANK[myRole] > ROLE_RANK[member.role]);

  const onRoleChange = async (newRole: string) => {
    if (newRole === member.role) return;
    try {
      await update.mutateAsync({
        membershipId: member.membership_id,
        payload: { role: newRole as MemberRole },
      });
      toast.success(`Updated ${member.email} to ${ROLE_LABEL[newRole as MemberRole]}.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not change role");
    }
  };

  const onRemove = async () => {
    const verb = isSelf ? "leave this business" : `remove ${member.email}`;
    if (!window.confirm(`Are you sure you want to ${verb}?`)) return;
    try {
      await remove.mutateAsync(member.membership_id);
      toast.success(isSelf ? "You left the business." : "Member removed.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not remove member");
    }
  };

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0">
        <p className="text-sm font-medium">
          {member.full_name ?? member.email}
          {isSelf && (
            <span className="ml-2 text-xs text-muted-foreground">(you)</span>
          )}
        </p>
        {member.full_name && (
          <p className="truncate text-xs text-muted-foreground">{member.email}</p>
        )}
        <p className="mt-0.5 text-[11px] text-muted-foreground">
          Joined {formatRelative(member.created_at)}
        </p>
      </div>
      <div className="flex items-center gap-2">
        {canEditRole ? (
          <Select
            value={member.role}
            onValueChange={onRoleChange}
            disabled={update.isPending}
          >
            <SelectTrigger className="h-8 w-32 text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {assignableRoles.map((r) => (
                <SelectItem key={r} value={r}>
                  {ROLE_LABEL[r]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ) : (
          <Badge variant={member.role === "owner" ? "default" : "secondary"}>
            {ROLE_LABEL[member.role]}
          </Badge>
        )}
        {canRemove && (
          <Button
            variant="ghost"
            size="sm"
            className="h-8 text-destructive"
            onClick={onRemove}
            disabled={remove.isPending}
          >
            {remove.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Trash2 className="h-4 w-4" />
            )}
            <span className="sr-only">
              {isSelf ? "Leave business" : "Remove member"}
            </span>
          </Button>
        )}
      </div>
    </li>
  );
}

function AddMemberDialog({
  businessId,
  myRole,
}: {
  businessId: string;
  myRole: MemberRole | null;
}) {
  const [open, setOpen] = useState(false);
  const add = useAddMember(businessId);
  const form = useForm<AddMemberValues>({
    resolver: zodResolver(addMemberSchema),
    defaultValues: { email: "", role: "member" },
  });

  const assignableRoles: MemberRole[] = myRole
    ? ROLE_OPTIONS.filter((r) => ROLE_RANK[r] <= ROLE_RANK[myRole])
    : ["member"];

  const onSubmit = async (values: AddMemberValues) => {
    try {
      await add.mutateAsync(values);
      toast.success(`Added ${values.email} as ${ROLE_LABEL[values.role]}.`);
      form.reset();
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not add member");
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm" variant="outline">
          <UserPlus className="h-4 w-4" />
          Add member
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add a member by email</DialogTitle>
          <DialogDescription>
            The person must already have an account. To onboard someone new
            without an account, create an invite code below instead.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="member-email">Email</Label>
            <Input
              id="member-email"
              type="email"
              autoComplete="email"
              {...form.register("email")}
            />
            {form.formState.errors.email && (
              <p className="text-xs text-destructive">
                {form.formState.errors.email.message}
              </p>
            )}
          </div>
          <div className="space-y-2">
            <Label>Role</Label>
            <Select
              defaultValue="member"
              onValueChange={(v) =>
                form.setValue("role", v as MemberRole, { shouldValidate: true })
              }
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {assignableRoles.map((r) => (
                  <SelectItem key={r} value={r}>
                    {ROLE_LABEL[r]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">
                Cancel
              </Button>
            </DialogClose>
            <Button type="submit" disabled={add.isPending}>
              {add.isPending ? "Adding…" : "Add member"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ── Invites ──────────────────────────────────────────────────────────────

function InvitesCard({
  businessId,
  invites,
  isLoading,
  isError,
  error,
  onRetry,
  myRole,
}: {
  businessId: string;
  invites: BusinessInvite[];
  isLoading: boolean;
  isError: boolean;
  error: unknown;
  onRetry: () => void;
  myRole: MemberRole | null;
}) {
  const revoke = useRevokeInvite(businessId);

  const onRevoke = async (inviteId: string) => {
    if (!window.confirm("Revoke this invite? Anyone holding the code won't be able to use it.")) return;
    try {
      await revoke.mutateAsync(inviteId);
      toast.success("Invite revoked.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not revoke");
    }
  };

  const activeInvites = invites.filter(
    (i) => !i.is_revoked && i.uses_count < i.max_uses,
  );
  const inactiveInvites = invites.filter(
    (i) => i.is_revoked || i.uses_count >= i.max_uses,
  );

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between space-y-0">
        <div>
          <CardTitle>Invite codes</CardTitle>
          <CardDescription>
            Share a code with someone outside this business — they redeem it
            during sign-up or on the join page after signing in.
          </CardDescription>
        </div>
        <CreateInviteDialog businessId={businessId} myRole={myRole} />
      </CardHeader>
      <CardContent>
        {isError ? (
          <ErrorState error={error} onRetry={onRetry} />
        ) : isLoading ? (
          <p className="text-sm text-muted-foreground">Loading invites…</p>
        ) : activeInvites.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No active invite codes. Create one to onboard a new teammate.
          </p>
        ) : (
          <ul className="divide-y">
            {activeInvites.map((inv) => (
              <li key={inv.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0 space-y-0.5">
                  <p className="text-sm">
                    <Badge variant="secondary" className="mr-2">
                      {ROLE_LABEL[inv.role]}
                    </Badge>
                    <span className="text-muted-foreground">
                      {inv.uses_count} / {inv.max_uses} used
                    </span>
                  </p>
                  <p className="text-[11px] text-muted-foreground">
                    Expires {formatDateTime(inv.expires_at)} · Created{" "}
                    {formatRelative(inv.created_at)}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-8 text-destructive"
                  onClick={() => onRevoke(inv.id)}
                  disabled={revoke.isPending}
                >
                  <Trash2 className="h-4 w-4" />
                  Revoke
                </Button>
              </li>
            ))}
          </ul>
        )}
        {inactiveInvites.length > 0 && (
          <details className="mt-3">
            <summary className="cursor-pointer text-xs text-muted-foreground hover:text-foreground">
              {inactiveInvites.length} expired / revoked / used-up
            </summary>
            <ul className="mt-2 divide-y border-t">
              {inactiveInvites.map((inv) => (
                <li
                  key={inv.id}
                  className="flex items-center justify-between gap-3 py-2 text-xs text-muted-foreground"
                >
                  <span>
                    {ROLE_LABEL[inv.role]} · {inv.is_revoked ? "revoked" : "used up"} ·{" "}
                    {formatRelative(inv.created_at)}
                  </span>
                </li>
              ))}
            </ul>
          </details>
        )}
      </CardContent>
    </Card>
  );
}

function CreateInviteDialog({
  businessId,
  myRole,
}: {
  businessId: string;
  myRole: MemberRole | null;
}) {
  const [open, setOpen] = useState(false);
  const [created, setCreated] = useState<CreatedInvite | null>(null);
  const create = useCreateInvite(businessId);
  const form = useForm<InviteValues>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { role: "member", expires_in_days: 7, max_uses: 1 },
  });

  const assignableRoles: MemberRole[] = myRole
    ? ROLE_OPTIONS.filter((r) => ROLE_RANK[r] <= ROLE_RANK[myRole])
    : ["member"];

  const onSubmit = async (values: InviteValues) => {
    try {
      const invite = await create.mutateAsync(values);
      setCreated(invite);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not create invite");
    }
  };

  const onClose = () => {
    setOpen(false);
    // Defer the reset so the dialog's exit animation doesn't flash a fresh form.
    setTimeout(() => {
      setCreated(null);
      form.reset({ role: "member", expires_in_days: 7, max_uses: 1 });
    }, 200);
  };

  return (
    <Dialog open={open} onOpenChange={(o) => (o ? setOpen(true) : onClose())}>
      <DialogTrigger asChild>
        <Button size="sm" variant="outline">
          <Plus className="h-4 w-4" />
          New invite
        </Button>
      </DialogTrigger>
      <DialogContent>
        {created ? (
          <InviteCreatedView invite={created} onClose={onClose} />
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>Create invite code</DialogTitle>
              <DialogDescription>
                The code is shown <strong>once</strong> after you click create —
                copy it before closing the dialog. We only store its hash.
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
              <div className="space-y-2">
                <Label>Role</Label>
                <Select
                  defaultValue="member"
                  onValueChange={(v) =>
                    form.setValue("role", v as MemberRole, { shouldValidate: true })
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {assignableRoles.map((r) => (
                      <SelectItem key={r} value={r}>
                        {ROLE_LABEL[r]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2">
                  <Label htmlFor="expires">Expires (days)</Label>
                  <Input
                    id="expires"
                    type="number"
                    min={1}
                    max={90}
                    {...form.register("expires_in_days")}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="uses">Max uses</Label>
                  <Input
                    id="uses"
                    type="number"
                    min={1}
                    max={1000}
                    {...form.register("max_uses")}
                  />
                </div>
              </div>
              <DialogFooter>
                <DialogClose asChild>
                  <Button type="button" variant="outline">
                    Cancel
                  </Button>
                </DialogClose>
                <Button type="submit" disabled={create.isPending}>
                  {create.isPending ? "Creating…" : "Create invite"}
                </Button>
              </DialogFooter>
            </form>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

function InviteCreatedView({
  invite,
  onClose,
}: {
  invite: CreatedInvite;
  onClose: () => void;
}) {
  const [copiedCode, setCopiedCode] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);

  const joinUrl =
    typeof window !== "undefined"
      ? `${window.location.origin}/join?code=${encodeURIComponent(invite.code)}`
      : "";

  const copy = async (value: string, kind: "code" | "link") => {
    try {
      await navigator.clipboard.writeText(value);
      if (kind === "code") {
        setCopiedCode(true);
        setTimeout(() => setCopiedCode(false), 1500);
      } else {
        setCopiedLink(true);
        setTimeout(() => setCopiedLink(false), 1500);
      }
    } catch {
      toast.error("Couldn't copy to clipboard");
    }
  };

  return (
    <>
      <DialogHeader>
        <DialogTitle>Invite created</DialogTitle>
        <DialogDescription>
          Copy the code or the join link now — once you close this dialog
          there&rsquo;s no way to see it again.
        </DialogDescription>
      </DialogHeader>
      <div className="space-y-3">
        <div className="space-y-2">
          <Label>Code</Label>
          <div className="flex items-center gap-2">
            <code className="flex-1 break-all rounded-md border bg-muted px-3 py-2 text-xs">
              {invite.code}
            </code>
            <Button
              size="sm"
              variant="outline"
              onClick={() => copy(invite.code, "code")}
            >
              {copiedCode ? (
                <Check className="h-4 w-4" />
              ) : (
                <Copy className="h-4 w-4" />
              )}
              Copy
            </Button>
          </div>
        </div>
        <div className="space-y-2">
          <Label>Join link</Label>
          <div className="flex items-center gap-2">
            <code className="flex-1 break-all rounded-md border bg-muted px-3 py-2 text-xs">
              {joinUrl}
            </code>
            <Button
              size="sm"
              variant="outline"
              onClick={() => copy(joinUrl, "link")}
            >
              {copiedLink ? (
                <Check className="h-4 w-4" />
              ) : (
                <Link2 className="h-4 w-4" />
              )}
              Copy
            </Button>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <CalendarClock className="h-3.5 w-3.5" /> Expires{" "}
          {formatDateTime(invite.expires_at)} · Role:{" "}
          <Badge variant="secondary">{ROLE_LABEL[invite.role]}</Badge>
        </div>
      </div>
      <DialogFooter>
        <Button onClick={onClose}>Done</Button>
      </DialogFooter>
    </>
  );
}
