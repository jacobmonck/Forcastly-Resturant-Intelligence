"use client";

import { useMutation } from "@tanstack/react-query";

import { waitlistApi, type WaitlistJoinInput } from "./api";

export function useJoinWaitlist() {
  return useMutation({
    mutationFn: (payload: WaitlistJoinInput) => waitlistApi.join(payload),
  });
}
