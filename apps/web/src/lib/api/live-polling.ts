/**
 * Lightweight "live polling" registry.
 *
 * Triggering a long-running backend job (engine evaluation, model retrain)
 * returns immediately with status="queued" — the user sees no change until
 * the worker finishes. To make that feel real-time the mutation hook calls
 * `startPolling(key)`; a paired query subscribes via `useIsPolling(key)`
 * and tightens its `refetchInterval` until the intent expires or the
 * matching data lands.
 *
 * Implementation is intentionally tiny: a module-level Map of
 * `key → expiresAt` plus a `useSyncExternalStore` shim so components
 * rerender when intents change. No queryClient coupling, so it composes
 * with any TanStack Query hook.
 */

import { useSyncExternalStore } from "react";

const DEFAULT_DURATION_MS = 5 * 60 * 1000;

const expiresAtByKey = new Map<string, number>();
const baselineByKey = new Map<string, string>();
const timeoutsByKey = new Map<string, ReturnType<typeof setTimeout>>();
const subscribers = new Set<() => void>();

function notify() {
  for (const cb of subscribers) cb();
}

function subscribe(cb: () => void): () => void {
  subscribers.add(cb);
  return () => {
    subscribers.delete(cb);
  };
}

function clearTimer(key: string): void {
  const t = timeoutsByKey.get(key);
  if (t !== undefined) {
    clearTimeout(t);
    timeoutsByKey.delete(key);
  }
}

export function startPolling(
  key: string,
  options: { durationMs?: number; baseline?: string } = {},
): void {
  const durationMs = options.durationMs ?? DEFAULT_DURATION_MS;
  clearTimer(key);
  expiresAtByKey.set(key, Date.now() + durationMs);
  if (options.baseline !== undefined) baselineByKey.set(key, options.baseline);
  // Schedule a self-stop so the natural expiration triggers a rerender;
  // without this subscribers wouldn't know when the polling window closes.
  timeoutsByKey.set(
    key,
    setTimeout(() => stopPolling(key), durationMs),
  );
  notify();
}

export function stopPolling(key: string): void {
  clearTimer(key);
  baselineByKey.delete(key);
  if (expiresAtByKey.delete(key)) notify();
}

/**
 * Snapshot value (typically a timestamp string) captured when polling
 * started. Queries compare freshly-fetched data against this to decide
 * when to stop polling early.
 */
export function getBaseline(key: string): string | undefined {
  return baselineByKey.get(key);
}

function isPollingNow(key: string): boolean {
  const expiresAt = expiresAtByKey.get(key);
  if (expiresAt === undefined) return false;
  if (Date.now() > expiresAt) {
    expiresAtByKey.delete(key);
    return false;
  }
  return true;
}

/**
 * Subscribe to a polling intent. Returns true while the intent is live,
 * false otherwise. Rerenders the calling component when the flag flips.
 *
 * Pass null to disable (e.g. when the businessId hasn't loaded yet) —
 * always returns false in that case.
 */
export function useIsPolling(key: string | null): boolean {
  return useSyncExternalStore(
    subscribe,
    () => (key ? isPollingNow(key) : false),
    () => false,
  );
}
