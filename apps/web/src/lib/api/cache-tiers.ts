/**
 * Centralized ``staleTime`` tiers, so individual feature hooks don't each
 * invent their own numbers and the defaults can be tuned in one place.
 *
 * Pick the tier based on **how often the underlying data changes in a
 * normal user session**, not how often a user might *want* to see fresh
 * data — TanStack Query's `staleTime` only controls automatic refetches;
 * any mutation (or explicit ``queryClient.invalidateQueries``) still
 * marks the cache invalid and triggers an immediate refetch.
 *
 * Treat these as guidance, not law. A hook that knows something the
 * tiers don't (e.g. "this is being polled because a job is in flight")
 * should set its own ``staleTime`` / ``refetchInterval`` and ignore
 * these constants.
 */
export const STALE_TIME = {
  /** Volatile — e.g. live job lists, notifications. */
  short: 10_000,
  /** Default-ish. Members, leaderboard, dashboard summary. */
  medium: 60_000,
  /** Stable — locations, items, suppliers. Rarely change mid-session. */
  long: 5 * 60_000,
  /** Essentially-static — me, businesses, ingredients. */
  static: 15 * 60_000,
} as const;

/**
 * Long ``gcTime`` for paginated lists so flipping pages doesn't blow
 * away the previous page's cache. Useful with ``placeholderData:
 * keepPreviousData`` for instant pagination.
 */
export const PAGINATED_GC_TIME = 15 * 60_000;
