"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useJoinWaitlist } from "@/features/waitlist/hooks";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  // Honeypot — never rendered to humans. Submissions with a value here
  // are silently dropped server-side.
  company_phone: z.string().optional(),
});

type FormValues = z.infer<typeof schema>;

export interface WaitlistFormProps {
  source: "hero" | "final_cta";
  /** Optional visual modifier — the final CTA renders on a dark band. */
  tone?: "light" | "dark";
}

export function WaitlistForm({ source, tone = "light" }: WaitlistFormProps) {
  const [joined, setJoined] = useState(false);
  const mutation = useJoinWaitlist();
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", company_phone: "" },
  });

  const onSubmit = async (values: FormValues) => {
    try {
      await mutation.mutateAsync({
        email: values.email.trim(),
        source,
        company_phone: values.company_phone || undefined,
      });
      setJoined(true);
    } catch (err) {
      // Surface server-shaped errors (rate-limit, 5xx, network) via toast.
      const message =
        err instanceof Error ? err.message : "Couldn't submit right now.";
      toast.error(message);
    }
  };

  if (joined) {
    return (
      <div
        role="status"
        className={
          tone === "dark"
            ? "rounded-md bg-white/10 p-4 text-sm text-white"
            : "rounded-md bg-emerald-50 p-4 text-sm text-emerald-900"
        }
      >
        <strong className="font-semibold">You&apos;re on the list.</strong> We&apos;ll be
        in touch as the next onboarding wave opens.
      </div>
    );
  }

  return (
    <form
      onSubmit={form.handleSubmit(onSubmit)}
      className="flex w-full max-w-md flex-col gap-2 sm:flex-row"
      noValidate
    >
      <div className="flex-1">
        <Label htmlFor={`waitlist-email-${source}`} className="sr-only">
          Email
        </Label>
        <Input
          id={`waitlist-email-${source}`}
          type="email"
          autoComplete="email"
          placeholder="you@restaurant.com"
          aria-invalid={!!form.formState.errors.email}
          {...form.register("email")}
        />
        {form.formState.errors.email && (
          <p className="mt-1 text-xs text-destructive">
            {form.formState.errors.email.message}
          </p>
        )}
      </div>
      <Button type="submit" disabled={mutation.isPending}>
        {mutation.isPending ? "Joining…" : "Join waitlist"}
      </Button>
      {/* Honeypot — invisible to humans, visible to bots. */}
      <input
        type="text"
        tabIndex={-1}
        aria-hidden="true"
        autoComplete="off"
        className="absolute left-[-9999px] h-0 w-0 opacity-0"
        {...form.register("company_phone")}
      />
    </form>
  );
}
