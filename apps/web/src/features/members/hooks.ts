"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type {
  AddMemberInput,
  CreateInviteInput,
  UpdateMemberInput,
  UUID,
} from "@/types/api";

import { membersApi } from "./api";

export function useMembers(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId ? queryKeys.members(businessId) : ["members", "none"],
    queryFn: () => membersApi.list(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.medium,
  });
}

export function useAddMember(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AddMemberInput) => membersApi.add(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.members(businessId) });
    },
  });
}

export function useUpdateMember(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      membershipId,
      payload,
    }: {
      membershipId: UUID;
      payload: UpdateMemberInput;
    }) => membersApi.update(businessId, membershipId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.members(businessId) });
    },
  });
}

export function useRemoveMember(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (membershipId: UUID) => membersApi.remove(businessId, membershipId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.members(businessId) });
    },
  });
}

export function useInvites(businessId: UUID | null) {
  return useQuery({
    queryKey: businessId ? queryKeys.invites(businessId) : ["invites", "none"],
    queryFn: () => membersApi.listInvites(businessId!),
    enabled: !!businessId,
    staleTime: STALE_TIME.medium,
  });
}

export function useCreateInvite(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateInviteInput) =>
      membersApi.createInvite(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.invites(businessId) });
    },
  });
}

export function useRevokeInvite(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (inviteId: UUID) => membersApi.revokeInvite(businessId, inviteId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.invites(businessId) });
    },
  });
}
