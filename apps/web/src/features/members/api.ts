import { apiFetch } from "@/lib/api/client";
import type {
  AddMemberInput,
  BusinessInvite,
  CreateInviteInput,
  CreatedInvite,
  InvitePreview,
  Member,
  Membership,
  UpdateMemberInput,
  UUID,
} from "@/types/api";

export const membersApi = {
  list: (businessId: UUID) =>
    apiFetch<Member[]>(`/businesses/${businessId}/members`),
  add: (businessId: UUID, payload: AddMemberInput) =>
    apiFetch<Member>(`/businesses/${businessId}/members`, {
      method: "POST",
      body: payload,
    }),
  update: (businessId: UUID, membershipId: UUID, payload: UpdateMemberInput) =>
    apiFetch<Member>(
      `/businesses/${businessId}/members/${membershipId}`,
      { method: "PATCH", body: payload },
    ),
  remove: (businessId: UUID, membershipId: UUID) =>
    apiFetch<void>(`/businesses/${businessId}/members/${membershipId}`, {
      method: "DELETE",
    }),

  listInvites: (businessId: UUID) =>
    apiFetch<BusinessInvite[]>(`/businesses/${businessId}/invites`),
  createInvite: (businessId: UUID, payload: CreateInviteInput) =>
    apiFetch<CreatedInvite>(`/businesses/${businessId}/invites`, {
      method: "POST",
      body: payload,
    }),
  revokeInvite: (businessId: UUID, inviteId: UUID) =>
    apiFetch<void>(`/businesses/${businessId}/invites/${inviteId}`, {
      method: "DELETE",
    }),

  previewInvite: (code: string) =>
    apiFetch<InvitePreview>(`/invites/preview`, {
      method: "POST",
      body: { code },
    }),
  redeemInvite: (code: string) =>
    apiFetch<Membership>(`/invites/redeem`, {
      method: "POST",
      body: { code },
    }),
};
