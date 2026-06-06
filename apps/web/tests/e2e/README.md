# End-to-end tests

Playwright tests that drive Chromium against the **real stack**: Next.js
frontend → FastAPI → Postgres → Redis → SeaweedFS. They catch the
classes of bug that pure-unit tests can't — CSP blocking a script,
token storage breaking, route guards misfiring, cross-tenant URLs
leaking data, atomic register-and-join races.

## Prerequisites

The docker compose stack must be up before running the suite.

```bash
# Recommended for E2E: disable the per-IP login rate limit so the suite
# can run many auth attempts from one IP without tripping the cap.
RATE_LIMIT_DISABLED=true \
  PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" \
  docker compose up -d --force-recreate api worker
```

`RATE_LIMIT_DISABLED` is **ignored in production** (see
`app/shared/rate_limit.py`) — flipping it on at home doesn't loosen
anything beyond your local stack.

The dev user (`dev@example.com` / `dev12345`) doesn't need to exist —
each test creates its own user via the API.

## Running

```bash
cd apps/web

# First time only: install browser binaries.
pnpm exec playwright install chromium

# Reuses the running ``next dev`` from the docker container.
PLAYWRIGHT_SKIP_WEBSERVER=1 pnpm test:e2e

# Or let Playwright manage its own dev server (slower; useful on CI).
pnpm test:e2e

# Open the HTML report after a failed run.
pnpm exec playwright show-report
```

## Files

| File | What it covers |
|---|---|
| `helpers.ts` | API-level fixtures: `createUser`, `createBusiness`, `createInvite`, `waitForApi`, plus `randomEmail`/`randomSlug` for per-test uniqueness. |
| `global-setup.ts` | Waits for `/health` before the run; emits a warning if `RATE_LIMIT_DISABLED` is unset. |
| `auth.spec.ts` | Sign-up → dashboard → sign-out → sign-in; wrong-password stays on `/sign-in`; unauth navigation to `/dashboard` redirects. |
| `invite.spec.ts` | Invite redemption via `/join?code=` → sign-up → dashboard; cross-tenant outsider can't see the private business. |

## Adding a test

1. **One test = one scenario.** Setup goes through `helpers.ts` (API),
   the actual flow goes through the UI.
2. **Always use `randomEmail()` / `randomSlug()`** so parallel runs
   don't collide on unique-constraint errors.
3. **No reliance on the seeded `dev@example.com` user** — that's a
   convenience for local exploration, not a fixture.
4. **Drive what's interesting through the UI.** Pure-API checks belong
   in pytest (`apps/api/tests/`), not here.

## Troubleshooting

* "API did not become ready" → `docker compose ps`; bring the stack up.
* "Too many sign-in attempts from this network" → you didn't set
  `RATE_LIMIT_DISABLED=true` before starting the stack. Flush the
  counters with `docker compose exec redis redis-cli --scan --pattern
  'rl:*' | xargs -r docker compose exec -T redis redis-cli del` or
  recreate api with the env var.
* "Empty bearer token" on an invitee test → previous test polluted
  localStorage; `await page.context().clearCookies()` at the top of
  the test.
