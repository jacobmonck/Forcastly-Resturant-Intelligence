"use client";

import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { AUTH_CHANGED_EVENT, authProvider, type AuthSession } from "./provider";

/**
 * React hook around the auth provider. Components use this to render the
 * current session and trigger sign-in/out. The dashboard layout uses it
 * to gate routes — if `session` is `null` after `loading` settles, redirect
 * to `/sign-in`.
 *
 * Listens for the ``AUTH_CHANGED_EVENT`` window event so all consumers
 * stay in sync when the API client clears the session after a 401 or
 * when sign-in/out happens in another component.
 */
export function useAuth() {
  const [session, setSession] = useState<AuthSession | null>(null);
  const [loading, setLoading] = useState(true);
  const queryClient = useQueryClient();

  useEffect(() => {
    let cancelled = false;

    const refresh = () => {
      authProvider
        .getSession()
        .then((s) => {
          if (!cancelled) setSession(s);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    };

    refresh();

    const onChanged = () => refresh();
    window.addEventListener(AUTH_CHANGED_EVENT, onChanged);
    // Cross-tab sign-in/out — `storage` only fires when a *different* tab
    // mutates the same key, so it's safe to handle alongside the in-tab
    // CustomEvent without double-firing.
    window.addEventListener("storage", onChanged);
    return () => {
      cancelled = true;
      window.removeEventListener(AUTH_CHANGED_EVENT, onChanged);
      window.removeEventListener("storage", onChanged);
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const s = await authProvider.signIn(email, password);
    setSession(s);
    return s;
  }, []);

  const signUp = useCallback(
    async (
      email: string,
      password: string,
      options?: { displayName?: string; inviteCode?: string },
    ) => {
      const s = await authProvider.signUp(email, password, options);
      setSession(s);
      return s;
    },
    [],
  );

  const signOut = useCallback(async () => {
    await authProvider.signOut();
    // Wipe cached tenant data so the next signed-in user can't briefly
    // see the previous user's businesses/forecasts before refetches land.
    queryClient.clear();
    setSession(null);
  }, [queryClient]);

  return { session, loading, signIn, signUp, signOut };
}
