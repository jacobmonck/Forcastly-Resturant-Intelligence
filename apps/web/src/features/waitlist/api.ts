import { apiFetch } from "@/lib/api/client";

export interface WaitlistJoinInput {
  email: string;
  source: "hero" | "final_cta";
  /**
   * Honeypot — bots fill every visible field. The real form leaves
   * this empty; only spam should populate it. Server silently drops
   * submissions where this is set.
   */
  company_phone?: string;
}

export interface WaitlistJoinResponse {
  status: "joined";
}

export const waitlistApi = {
  join: (payload: WaitlistJoinInput) =>
    apiFetch<WaitlistJoinResponse>("/waitlist", {
      method: "POST",
      body: payload,
    }),
};
