"use client";

import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";

import { ApiError } from "@/lib/api/errors";

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // 60s default — most data isn't changing in the typical
            // navigate-away-and-back window. Volatile data (forecasts,
            // notifications, members) opts in to shorter; stable data
            // (locations, items, businesses) opts in to longer via the
            // ``STALE_TIME`` tiers in ``lib/api/cache-tiers.ts``.
            staleTime: 60_000,
            // Keep cached results alive 10 min after the last subscriber
            // unmounts. Lets the user click back to a page they were
            // just on and see data immediately (no skeleton flash).
            gcTime: 10 * 60_000,
            refetchOnWindowFocus: false,
            refetchOnMount: false,
            // Don't retry 4xx — the backend has already told us what's wrong
            // and a retry isn't going to fix a validation error.
            retry: (failureCount, error) => {
              if (error instanceof ApiError) {
                if (error.status >= 400 && error.status < 500) return false;
              }
              return failureCount < 2;
            },
          },
          mutations: {
            retry: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={client}>
      {children}
      <Toaster richColors closeButton position="top-right" />
    </QueryClientProvider>
  );
}
