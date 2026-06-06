/**
 * Dashboard-wide route loading fallback.
 *
 * Rendered by Next.js whenever a route segment under `/(dashboard)` is
 * navigating and the next page's code chunk hasn't loaded yet. Pages
 * inside that are *cache-warm* (placeholderData / keepPreviousData)
 * skip this entirely — Next.js only shows the fallback when the next
 * page actually suspends. For the cold-start case, this is the first
 * thing the user sees, so make it cheap and laid-out roughly like a
 * page so layout shift is minimal when the real content lands.
 */
export default function DashboardLoading() {
  return (
    <div className="space-y-6" aria-busy="true" aria-live="polite">
      <div className="flex items-baseline justify-between border-b pb-4">
        <div className="h-7 w-48 animate-pulse rounded-md bg-muted" />
        <div className="h-8 w-32 animate-pulse rounded-md bg-muted" />
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="h-28 animate-pulse rounded-lg border bg-card"
            style={{ animationDelay: `${i * 60}ms` }}
          />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-lg border bg-card" />
    </div>
  );
}
