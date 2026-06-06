# Restaurant Intelligence Platform — Handoff #2

**Date written:** 2026-06-06
**Supersedes:** `handoff.md` (2026-06-04) — that document is still
correct for everything it described (bootstrap, dashboard, champion/
challenger forecasting, model persistence). This file picks up there
and details what shifted underneath those layers since.
**Working dir:** `/Users/jacob/Desktop/resturant-intelligence`
**Primary user:** jacobamonck@gmail.com

---

## TL;DR — what's different now

The platform is no longer pre-auth. Every protected API route requires a
JWT; every business-scoped route additionally verifies an active
`Membership`. A three-role team model (owner / admin / member) is live
with invite codes (SHA-256 hashed, plaintext returned once), the
`/team` page, and a `/join?code=…` flow that atomically register-and-
joins on sign-up. The frontend got an emerald-primary refresh, a
snappier query-cache strategy, optimistic updates on notifications, and
a Playwright E2E harness with CI. A full security audit closed every
finding from critical through low.

The forecasting + ordering domains in the original handoff are
unchanged; this document does not re-describe them.

---

## What got built since 2026-06-04

### 1. Real-time UI polling for forecasts + leaderboard

The forecast jobs table already polled when an active job existed.
The leaderboard and trained-models cards did not. Both now do — but
only while a long-running async action is actually pending. Mechanism:

- `apps/web/src/lib/api/live-polling.ts` — module-level Map of
  `key → expiresAt` plus a `useSyncExternalStore` shim. A mutation
  flags `startPolling(key, { baseline })`; a query reads `useIsPolling`
  to tighten its `refetchInterval`.
- Bundles the "baseline timestamp" so a query stops polling early when
  data fresher than the trigger lands.
- Visible UX: pulsing emerald "Live" / "Evaluating" / "Training" badges
  on each card while polling is active.

### 2. Manual engine override UI

The champion/challenger row used to be SQL-only. Now:

- `POST /businesses/{id}/forecast-engine/choice {horizon_bucket, chosen_engine}`
  — owner/admin only, writes `source="manual"`.
- The evaluator's `_upsert_choice` respects `source="manual"` — fresh
  metrics still recorded for the leaderboard, but the chosen engine
  isn't overwritten until the user re-pins or evaluates.
- Frontend: per-bucket dropdown + Pin button on the leaderboard card.

### 3. JWT auth + multi-tenancy enforcement

**Backend:**

- `app/modules/auth/` — `tokens.py` (HS256, 7-day expiry, `secret_key`),
  `service.py` (register, authenticate — bcrypt direct, **not** passlib;
  passlib 1.7.4 is broken with bcrypt 4.x+), `router.py`
  (`POST /auth/register`, `POST /auth/login`), `schemas.py`.
- `app/dependencies.py` — `get_current_user` validates the bearer
  token; `require_business_access` runs that plus a `Membership`
  check when `{business_id}` is in the path. Superusers bypass.
- `app/main.py` — every non-auth router is included with
  `dependencies=[Depends(require_business_access)]`, so auth is
  opt-out, not opt-in. Auth + health/ready remain public.
- `app/shared/security.py` — rewritten to use the `bcrypt` library
  directly. `passlib[bcrypt]` was removed from deps.

**Frontend:**

- `lib/auth/provider.ts` — `ApiAuthProvider` calls `/auth/login`/
  `/auth/register`, stores `ri.auth.token` + a `ri.auth.session`
  snapshot in localStorage, emits an `AUTH_CHANGED` window event.
- `lib/api/client.ts` — on 401 calls `authProvider.signOut()` so the
  dashboard layout's `useAuth` redirect kicks in.
- `lib/auth/use-auth.ts` — listens for `AUTH_CHANGED` + cross-tab
  `storage`; clears the TanStack Query cache on sign-out so stale
  tenant data can't leak.

**Dev seed:**

- `scripts/seed_dev_user.py` — creates `dev@example.com` / `dev12345`
  as a *regular* user (not superuser) and grants owner Membership only
  on businesses that currently have **no** active members. Self-heals
  by revoking any leftover dev-user memberships on businesses owned by
  other accounts.

**Tests:** `tests/modules/auth/test_auth.py` covers the real auth
pipeline end-to-end without overrides.

### 4. Team module

`app/modules/members/` — fully new domain.

- Roles: `owner > admin > member`. Rank table in
  `permissions.ROLE_RANK`.
- Endpoints (all under the protected routers, all run through
  `require_business_access` first):
  - `GET /businesses/{id}/members` — any active member
  - `POST /businesses/{id}/members {email, role}` — admin+
  - `PATCH /businesses/{id}/members/{membership_id} {role?, is_active?}`
  - `DELETE /businesses/{id}/members/{membership_id}` — self-leave
    allowed even by `member`; admin+ for others
  - `GET /businesses/{id}/invites` — admin+ (codes never returned;
    only their hashes exist in the DB)
  - `POST /businesses/{id}/invites {role, expires_in_days, max_uses}` —
    admin+; returns the plaintext code **once**
  - `DELETE /businesses/{id}/invites/{invite_id}` — admin+
  - `POST /invites/preview {code}` — any authed user; shows
    business + role before commit
  - `POST /invites/redeem {code}` — atomic `UPDATE…WHERE
    uses_count < max_uses` claim, then membership create/reactivate
- `POST /auth/register` accepts an optional `invite_code` and validates
  the invite **before** creating the user. Bad code → 404 with no user
  row written.
- Frontend: `apps/web/src/app/(dashboard)/team/page.tsx` + the
  `/join` page outside the dashboard for the redeem flow.
- New migration: `c4a51d8a91b2_business_invites.py` adds the
  `business_invites` table.

### 5. Security audit + fixes

A full audit closed everything actionable. By severity:

**Critical:**

- **C1** `app/main.py:create_app()` refuses to boot in
  staging/production with `secret_key="change-me"` or
  `s3_secret_key="seaweed-dev-secret"`.
- **C2** POS access tokens are now Fernet-encrypted at rest via
  `app/shared/crypto.py`. Legacy plaintext rows tolerated with a
  warning so the rollout doesn't need a coordinated re-encrypt.
- **C3** `serialize_bundle`/`deserialize_bundle` in
  `engine/lightgbm_engine.py` HMAC-sign the bytes (domain-separated
  `"model-bundle:" + secret_key`) before joblib touches them. Pickle
  bytes never reach `joblib.load` without a verified MAC.

**High:**

- **H1** `PATCH /businesses/{id}` now requires admin role; `is_active=false`
  requires owner specifically.
- **H2** `POSSyncService.run_sync(connection_id, business_id)` — the
  body's `connection_id` is filtered by the path's `business_id` so a
  user with access to A can't trigger a sync on B's POS.
- **H3** `/auth/register` no longer says "An account with that email
  already exists" — generic message instead, reduces enumeration.
  Combined with M1 rate limiting.
- **H4** `InviteService.redeem` uses an atomic
  `UPDATE business_invites SET uses_count = uses_count + 1 WHERE
  uses_count < max_uses AND is_revoked = false` — two concurrent
  redemptions can no longer both succeed against a `max_uses=1` invite.
- **H5** `add_by_email` re-activation now runs
  `permissions.assert_can_modify_target` against the existing row, so
  an admin can't downgrade a previously-removed owner to member by
  "re-adding" them.

**Medium:**

- **M1** Rate limiter — `app/shared/rate_limit.py`. Backends:
  `RedisBackend` (prod/dev) using `INCR`+`EXPIRE`, `InMemoryBackend`
  (test) for unit tests + the disable-by-default test fixture.
  Limits: login 10/IP/5min + 5/email/hr; register 5/IP/hr; invite
  redeem 30/IP/min. Fails open on backend errors. Production
  refuses to honor `RATE_LIMIT_DISABLED`.
- **M3** Security headers in `apps/web/next.config.ts`: CSP
  (`frame-ancestors 'none'`, `connect-src` includes the api origin),
  X-Frame-Options DENY, X-Content-Type-Options, Referrer-Policy,
  Permissions-Policy, HSTS (prod only).
- **M4** Dead Square webhook handler removed; comment notes what re-
  adding it correctly would require (unauthenticated router + HMAC
  signature verification).
- **M5** `assert_can_modify_target` uses `<` (strict) instead of `<=`,
  so peer-rank actions are allowed: owner→owner, admin→admin.
- **M6** New migration `d7c2f3e85b91_membership_unique.py` adds
  `UniqueConstraint("business_id", "user_id")` on memberships. The
  upgrade deduplicates pre-existing offenders first (keeps newer row).

**Low:**

- **L1** Production startup also blocks the default `s3_secret_key`.
- **L4** `MemberService.add_by_email` treats `User.is_active=False`
  identically to "no user with that email" — no enumeration of
  deactivated accounts.
- **L5** `apiClient` (openapi-fetch) gained `onRequest`/`onResponse`
  middleware mirroring `apiFetch`. A feature migrating from the
  hand-typed client to the generated one no longer silently loses
  auth.

Intentionally not fixed:

- L2 `/health` + `/ready` stay unauthenticated (load balancers need
  them — gate at the LB in prod).
- L3 traceback logging — standard practice; ops concern.
- L6 password policy length-only — deferred until there's email
  verification to combine with.

### 6. Snappiness pass (Tier 1)

Backend latencies are 4–30ms; perceived slowness was all frontend.

- `apps/web/src/app/providers.tsx` — `staleTime: 60_000`,
  `gcTime: 10 * 60_000`, `refetchOnMount: false`.
- New `apps/web/src/lib/api/cache-tiers.ts` — `STALE_TIME.short`/`medium`
  /`long`/`static` (10s / 60s / 5min / 15min), plus `PAGINATED_GC_TIME`.
- Every feature hook bumped to the right tier; all paginated queries
  set `placeholderData: keepPreviousData` so flipping pages doesn't
  blink to empty.
- `useMarkNotificationRead` + `useMarkAllNotificationsRead` use
  optimistic updates with rollback on failure — the bell badge and
  row state flip immediately on click.
- `apps/web/src/app/(dashboard)/loading.tsx` — route-level skeleton so
  cold navigation has instant feedback while the JS chunk loads.
- Sidebar links set `prefetch` explicitly so `next dev` matches the
  production hover-prefetch behavior.

### 7. Color refresh

- Brand primary is now emerald (`hsl(160 84% 35%)`).
- Page background is a soft warm off-white (`hsl(30 33% 99%)`).
- Five named chart colors `--chart-1..5` for multi-series plots.
- Sidebar: gradient logo mark + per-route icon tints (forecasts=violet,
  weather=amber, recipes=pink, …); active row tinted with primary.
- Dashboard summary cards take a `tone` prop and render a colored icon
  square + matching ring.
- Demand chart uses a gradient-filled uncertainty band; emerald
  expected line + sky actuals line.
- Auth pages get a gradient backdrop with two blurred color blobs and
  a centered chef-hat logo above the form.

### 8. E2E testing (Playwright)

`apps/web/tests/e2e/` — 7 tests, runs against the *real* stack:

- `helpers.ts` — API factories (`createUser`, `createBusiness`,
  `createInvite`, `waitForApi`, `randomEmail`, `randomSlug`). All
  emails use `@e2e.example.com` — the backend's `EmailStr` rejects
  the `.test` TLD as IETF-reserved.
- `global-setup.ts` — waits for `/health`, warms the dev routes via
  plain `fetch()` so the timed assertions don't eat the first cold
  compile.
- `auth.spec.ts` — 3 tests: sign-up → dashboard → sign-out → sign-in;
  wrong-password stays on `/sign-in`; unauth → `/dashboard` redirects.
- `invite.spec.ts` — 2 tests: invitee redeems via `/join?code=` →
  `/sign-up?invite=` → atomic register+join; cross-tenant outsider
  can't see a private business via direct URL.
- `forecast-lifecycle.spec.ts` — owner queues a forecast through the
  UI; job appears in the table; Live badge shows; cross-tenant cache
  isolation holds. (Does **not** wait for the worker to complete —
  that needs `FORECAST_ENGINE=test_mock` + seeded sales and belongs
  in a separate lifecycle suite.)
- `members.spec.ts` — owner adds member by email, promotes to admin,
  removes.

Operational pieces:

- `scripts/e2e-stack.sh` — one-command runner. Brings stack up with
  `RATE_LIMIT_DISABLED=true`, waits for health, runs Playwright.
  Pass `--down` to tear down after.
- `pnpm test:e2e:stack` script wraps the above.
- `.github/workflows/e2e.yml` — full CI pipeline. Spins up compose,
  runs migrations, runs pytest as a gate, builds **production**
  Next.js (`pnpm build && pnpm start` — eliminates the dev-mode
  cold-compile flakiness), runs Playwright with `PLAYWRIGHT_WORKERS=4`,
  uploads HTML report + traces + compose logs on failure.
- Playwright config: `workers: 1` locally (next dev cold-compile
  contention), `expect.timeout: 15_000`, `navigationTimeout: 30_000`,
  `retries: 1` local / `2` CI.

---

## Outstanding / known limitations

- **No email/phone verification.** Sign-up creates an active account
  immediately. The H3 fix and rate limiting are the only enumeration
  mitigations.
- **Self-leave UI vs the last owner.** Backend correctly blocks
  removing or demoting the last active owner; the UI doesn't
  pre-disable the button so the user gets a server-side toast error.
  Cosmetic; the constraint holds.
- **POS Square webhook is gone.** Re-adding it requires a separate
  unauthenticated router + HMAC signature verification — comment in
  `pos_integrations/router.py` spells out exactly what's needed.
- **Migrate bind-mount remains in place** so autogenerated migrations
  don't vanish (added during the original handoff session). All three
  new migrations (c4a51d8a91b2_business_invites,
  d7c2f3e85b91_membership_unique, plus the older ones) live under
  `apps/api/alembic/versions/`.
- **Forecast lifecycle E2E only verifies queueing.** Real
  completion-path testing needs `FORECAST_ENGINE=test_mock` + seeded
  sales — out of scope for Pass 2.
- **Per-business drift threshold** still hardcoded at 1.20 (audit M-
  level, not fixed). Coffee-shop noise vs fine-dining stability still
  uses one threshold.
- **No promotions/events covariates yet.** Pipeline accepts them;
  nothing populates them. Still the highest-leverage accuracy lever
  available.
- **JWT in localStorage.** Mitigated by the CSP added in M3 but still
  XSS-exposed. Acceptable for an internal MVP; document this trade-off
  before any external rollout.
- **`tests/conftest.py` overrides `get_current_user` and
  `require_business_access`** with a superuser fixture. Most module
  tests therefore don't exercise authorization. The dedicated
  `tests/modules/auth/test_auth.py` + `tests/modules/members/test_members.py`
  use a fresh client *without* overrides, so the real auth pipeline
  is covered there.

---

## Operational gotchas (additions to the original handoff)

These layer on top of the docker / PATH / `uv lock` notes from the
original.

- **Auth changes require a rebuild.** The api image bakes the source;
  `docker compose up -d --force-recreate api worker` alone won't pick
  up Python changes. Always `docker compose build api worker` first.
- **`SECRET_KEY` rotation invalidates** every persisted POS token *and*
  every persisted LightGBM model bundle. Plan a coordinated rotation
  or be prepared to reconnect Square + retrain models.
- **Rate limit defaults** trip after ~10 login attempts from one IP in
  5 minutes. For E2E (and for repeated curl debugging), bring the
  stack up with `RATE_LIMIT_DISABLED=true` — production *ignores* the
  flag regardless. Flush counters at runtime with:
  ```bash
  docker compose exec redis redis-cli --scan --pattern 'rl:*' | \
    xargs -r docker compose exec -T redis redis-cli del
  ```
- **Test emails MUST use a non-reserved TLD.** `pydantic[email]`'s
  validator rejects `.test`. The E2E helper uses `@e2e.example.com`.
- **Seed script needs every model module imported** before any query
  runs (SQLAlchemy registry resolves `relationship` strings at first
  use). `scripts/seed_dev_user.py` already does this; copy the pattern
  for any new admin script.
- **Sonner toasts are rendered as `<ol><li>`** — Playwright `li`
  matchers will pick the toast up too if you don't scope to a parent.
  Use `page.locator("ul li", { hasText: … })` on the team page.

---

## File index (additions / changes since handoff #1)

**Backend, new:**

- `apps/api/src/app/modules/auth/{__init__,tokens,schemas,service,router}.py`
- `apps/api/src/app/modules/members/{__init__,models,schemas,permissions,service,router}.py`
- `apps/api/src/app/shared/crypto.py`
- `apps/api/src/app/shared/rate_limit.py`
- `apps/api/alembic/versions/c4a51d8a91b2_business_invites.py`
- `apps/api/alembic/versions/d7c2f3e85b91_membership_unique.py`
- `apps/api/scripts/seed_dev_user.py`
- `apps/api/tests/modules/auth/`, `tests/modules/members/`,
  `tests/modules/pos_integrations/`, `tests/shared/`,
  `tests/modules/forecasting/test_bundle_hmac.py`

**Backend, modified:**

- `apps/api/src/app/config.py` — `rate_limit_disabled` field
- `apps/api/src/app/main.py` — startup checks, auth router, protected
  router list, new model import
- `apps/api/src/app/dependencies.py` — `get_current_user`,
  `require_business_access`
- `apps/api/src/app/exceptions.py` — `RateLimitedError`
- `apps/api/src/app/modules/businesses/{models,repository,service,router,schemas}.py`
  — role-based update gate, scope-to-membership list
- `apps/api/src/app/modules/users/models.py` — `Membership`
  `UniqueConstraint`
- `apps/api/src/app/modules/users/router.py` — `/me` requires auth
- `apps/api/src/app/modules/pos_integrations/{models,router,service}.py`
  — Fernet encryption + IDOR fix
- `apps/api/src/app/modules/forecasting/engine/lightgbm_engine.py`
  — HMAC-signed bundles
- `apps/api/src/app/shared/security.py` — direct bcrypt (no passlib)
- `apps/api/tests/conftest.py` — `test_user` fixture + auth override

**Frontend, new:**

- `apps/web/src/lib/api/cache-tiers.ts`
- `apps/web/src/lib/api/live-polling.ts`
- `apps/web/src/features/members/{api,hooks}.ts`
- `apps/web/src/features/forecast-engine/{api,hooks,leaderboard-card}.ts(x)`
- `apps/web/src/features/trained-models/{api,hooks,registry-card}.ts(x)`
- `apps/web/src/app/(dashboard)/loading.tsx`
- `apps/web/src/app/(dashboard)/team/page.tsx`
- `apps/web/src/app/join/page.tsx`
- `apps/web/tests/e2e/` — entire directory

**Frontend, modified:**

- `apps/web/src/lib/auth/{provider,use-auth}.ts` — real auth provider
- `apps/web/src/lib/api/client.ts` — auth interceptor on both clients;
  401 → signOut
- `apps/web/src/types/api.ts` — `Member`, `BusinessInvite`,
  `CreatedInvite`, role types
- `apps/web/src/lib/api/query-keys.ts` — `members`, `invites` keys
- `apps/web/src/features/*/hooks.ts` — every feature now uses the
  shared `STALE_TIME` tiers + `keepPreviousData` for paginated lists
- `apps/web/src/features/notifications/hooks.ts` — optimistic mark-read
- `apps/web/src/app/(auth)/{sign-in,sign-up,layout}.tsx` — invite-code
  field on sign-up, gradient backdrop, brand mark
- `apps/web/src/components/layout/sidebar.tsx` — gradient logo, per-
  route icon tints, explicit `prefetch`
- `apps/web/src/components/charts/demand-chart.tsx` — gradient band,
  multi-color palette
- `apps/web/src/app/globals.css`, `apps/web/tailwind.config.ts` —
  emerald palette, chart colors, info badge variant
- `apps/web/next.config.ts` — security headers
- `apps/web/playwright.config.ts` — global-setup, timeouts, worker
  policy
- `apps/web/package.json` — `test:e2e:stack` script

**Infrastructure:**

- `docker-compose.yml` — `RATE_LIMIT_DISABLED` passthrough; the
  `migrate` bind-mount on `./apps/api/alembic` was added during
  handoff #1 but is still load-bearing
- `scripts/e2e-stack.sh`
- `.github/workflows/e2e.yml`

---

## Verification recipes (additions)

**Run the full E2E suite against a fresh stack (one command):**
```bash
pnpm -C apps/web test:e2e:stack          # stays up after
pnpm -C apps/web test:e2e:stack --down   # tears down after
pnpm -C apps/web test:e2e:stack tests/e2e/auth.spec.ts  # forward args
```

**Sign in via the API:**
```bash
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"dev@example.com","password":"dev12345"}'
```

**Seed (or re-heal) the dev user after a re-seed:**
```bash
docker compose exec api /app/.venv/bin/python scripts/seed_dev_user.py
```

**Create + redeem an invite from the CLI:**
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"dev@example.com","password":"dev12345"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
BID=8f65bec1-b604-47fb-9355-5339503ab689

curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"role":"member","expires_in_days":7,"max_uses":1}' \
  "http://localhost:8000/api/v1/businesses/$BID/invites"
```

**Check rate-limit state for an IP:**
```bash
docker compose exec redis redis-cli --scan --pattern 'rl:*'
docker compose exec redis redis-cli get 'rl:auth.login.ip:172.18.0.1'
```

**Run only the backend test suite:**
```bash
cd apps/api && .venv/bin/python -m pytest tests/ -q
# 128 tests pass as of writing
```

**Manually verify CSP headers are served:**
```bash
curl -sI http://localhost:3000/sign-in | grep -E '^(Content-Security|X-Frame|X-Content|Referrer|Permissions)'
```

---

## Updated user preferences (delta from handoff #1)

The original preferences still hold (terse updates, architectural walk-
throughs, picks the comprehensive option, prefers manual + automated
triggers together, SeaweedFS not MinIO, production-ready feel). The
additional patterns observed across the last two sessions:

- **Wants tests for new behavior.** Three audit fixes shipped with new
  regression tests; the pattern was confirmed for subsequent batches.
- **Prefers in-place verification over hypothetical tests.** When asked
  to verify, run the actual API or run Playwright — don't claim it
  works without evidence.
- **Authorized rebuilds when asked** ("rebuild and verify it all
  works"), but otherwise prefers to defer rebuilds. Surface the
  rebuild requirement at the end of a change instead of triggering it
  mid-stream.
- **Asked for "more color"** in the UI — the response was the emerald-
  primary refresh + per-section tints. Light, food-warm palette
  preferred over a dark/tech aesthetic.

---

## Glossary additions

- **Acting role / target role** — in team permissions: the role of the
  user making a request vs the role of the user being modified.
- **Atomic register-and-join** — `/auth/register` with an `invite_code`
  validates the invite first, then creates the user, then redeems the
  invite, all in one transaction. A bad code never produces a half-
  created account.
- **Live polling** — the engine leaderboard / trained-models cards
  poll every 3s while a triggered mutation is in flight, then stop on
  fresh data. Module is `lib/api/live-polling.ts`.
- **Cache tiers** — the four named `STALE_TIME` constants in
  `lib/api/cache-tiers.ts`. Hooks pick a tier rather than inventing
  numbers.
- **Self-heal seed** — `seed_dev_user.py` not only creates the dev
  user but also revokes any memberships it shouldn't have and
  downgrades it from superuser if a previous run elevated it.
- **`RATE_LIMIT_DISABLED`** — env var honored only in non-production.
  Required for E2E (the per-IP cap would trip on the third login).

---

**End of handoff #2. The original `handoff.md` remains valid for
everything it described; this document is the delta. Read both
top-to-bottom and you have everything.**
