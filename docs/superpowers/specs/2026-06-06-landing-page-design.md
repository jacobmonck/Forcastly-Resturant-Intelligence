# Landing Page — Design Spec

**Date:** 2026-06-06
**Status:** Approved for implementation planning
**Owner:** jacobamonck@gmail.com

## Goal

Replace the current `/` route (which silently redirects to `/sign-in` or `/dashboard`) with a public marketing landing page targeting prospective customers — restaurant operators and the technical staff who vet platforms on their behalf. Primary conversion is **email capture into a waitlist** persisted in our Postgres backend. The page must read clearly for non-technical operators (GMs, owners, kitchen leads) *and* give technical evaluators (CTOs, engineers, data leads) confidence in the platform's depth.

## Scope

**In scope:**
- New marketing route group with a single page at `/`
- Comprehensive page: nav, hero (with email capture + dashboard preview), stats strip, problem section, features grid (4 cards), how-it-works (3 steps), FAQ, final CTA, footer
- Auth-aware navigation: shows "Sign in" when logged out, "Go to app" when logged in
- Backend `waitlist_entries` table, public `POST /api/v1/waitlist` endpoint with rate limiting, email validation, idempotent re-submits, and honeypot anti-spam
- Frontend waitlist form with TanStack Query mutation, success/error states
- SEO metadata (title, description, OG placeholder)
- Unit, integration, and Playwright E2E tests

**Out of scope (deferred):**
- Admin view of waitlist entries (separate spec)
- Email confirmation flow (no transactional email in v1)
- Disposable-email-domain blocking
- CAPTCHA (add only if abuse appears)
- `/privacy`, `/terms`, `/pricing` pages (will reuse the marketing layout once needed)
- Visual regression / screenshot diff tests (copy churn too high in v1)
- Mobile-specific responsive design tests (manual QA pass)

## Decisions Locked During Brainstorming

| Decision | Choice |
|---|---|
| Audience | Prospective customers (sales) |
| Primary CTA | Waitlist email capture |
| Content scope | Comprehensive marketing page |
| Visual direction | Direction D — dashboard-forward classic SaaS |
| Routing | `/` always shows landing (even for authed users); nav swaps Sign in ↔ Go to app |
| Waitlist backend | Postgres table on our FastAPI backend (no third-party provider) |
| Brand name | "Restaurant Intelligence" (working name, matches repo) |

## Architecture

### Frontend (`apps/web`)

New route group under `apps/web/src/app/`:

```
(marketing)/
  layout.tsx          ← marketing chrome (nav + footer)
  page.tsx            ← landing RSC; composes sections in order
page.tsx              ← DELETED (the (marketing) group resolves to /)
```

The existing `app/page.tsx` redirect logic is removed. The route group's `page.tsx` becomes the new `/` resolver.

Section components under `apps/web/src/components/landing/`:

| File | Type | Reason |
|---|---|---|
| `marketing-nav.tsx` | Client | Needs `useAuth()` to swap Sign in ↔ Go to app |
| `hero.tsx` | RSC | Headline, subhead; embeds `waitlist-form.tsx` and `dashboard-preview.tsx` |
| `dashboard-preview.tsx` | RSC | Inline SVG sparkline + chip strip; no real data |
| `stats-strip.tsx` | RSC | Static |
| `problem-section.tsx` | RSC | Static |
| `features-grid.tsx` | RSC | Static |
| `how-it-works.tsx` | RSC | Static |
| `faq.tsx` | Client | Local `useState` for accordion; items expand independently |
| `final-cta.tsx` | RSC | Reuses `waitlist-form.tsx` |
| `marketing-footer.tsx` | RSC | Static |
| `waitlist-form.tsx` | Client | Form state, TanStack Query mutation, success/error UI |

**Client island surface** is intentionally minimal — three files. Everything else stays RSC for fast first paint.

**Auth-aware nav behavior:**
- Logged out → "Sign in" link + "Join waitlist" anchor-button (scrolls to hero form)
- Logged in → "Go to app" button → `/dashboard`
- During `useAuth().loading` → render the logged-out shell (no flash to authed state); swap when session resolves

**Styling:** Tailwind + existing shadcn primitives (`Button`, `Input`). New CSS only where shadcn doesn't cover it (stats strip left-border, gradient on final CTA).

**SEO:** `metadata` export in `(marketing)/page.tsx` — title, description, OG image (placeholder PNG until brand assets exist). `robots` allows indexing.

### Backend (`apps/api`)

#### Schema

New SQLAlchemy model:

```python
# apps/api/src/<app>/models/waitlist.py
class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"

    id: UUID                  # primary key, default uuid4
    email: str                # citext, unique, indexed
    source: str | None        # "hero" | "final_cta"
    referrer: str | None      # document.referrer at submit time, truncated to 1024 chars
    user_agent: str | None    # truncated to 512 chars
    ip_hash: str              # SHA-256(ip + server_salt); never raw IP
    created_at: datetime
```

- `email` is `citext` with a unique index so `Test@Foo.com` and `test@foo.com` are the same row.
- `ip_hash` salt comes from env (`WAITLIST_IP_SALT`), required at boot.
- New Alembic revision creates the table and ensures the `citext` extension is installed.

#### Endpoint — `POST /api/v1/waitlist`

- **Public** (no auth dependency).
- Request body (Pydantic):
  ```python
  class WaitlistCreateIn(BaseModel):
      email: EmailStr
      source: Literal["hero", "final_cta"] | None = None
      company_phone: str | None = None  # honeypot
  ```
- Response:
  ```python
  class WaitlistCreateOut(BaseModel):
      status: Literal["joined"]  # always "joined" — anti-enumeration
  ```
- **Anti-enumeration:** Response always returns `{"status": "joined"}` whether the email was new or a duplicate. The UI cannot distinguish. This prevents using the endpoint to confirm whether an address is on the list.
- Server captures `ip`, `user_agent`, `referrer` from request headers itself — never trusted from the client body.
- Email is trimmed and lowercased before persist.
- Honeypot: if `company_phone` is non-empty, silently return success without inserting (drop the submission).

#### Rate Limiting

Reuse existing rate-limit middleware. Honors `RATE_LIMIT_DISABLED=1` for e2e (per [[e2e-testing]]).

- **5 submissions per IP-hash per hour** (primary defense)
- **20 submissions per email per day** (idempotency means a real user never hits this; safety net for abuse patterns)
- On limit exceeded: 429.

#### Anti-abuse

- Rate limits (above)
- Honeypot field (silently drops bot submissions)
- **No CAPTCHA in v1.** Add hCaptcha only if spam appears in practice.

### Data Flow

```
Visitor submits hero form
  → waitlist-form.tsx (client)
  → TanStack Query mutation
  → POST /api/v1/waitlist  { email, source: "hero" }
  → middleware: rate limit check
  → handler: validate, lowercase email, hash IP, capture UA/referrer from headers
  → honeypot check (if company_phone filled → silent return)
  → INSERT ... ON CONFLICT (email) DO NOTHING
  → return { status: "joined" }
  → UI: replace form with "You're on the list" inline state
```

## Page Content (Locked)

### Nav
Logo "Restaurant Intelligence" · anchor links (Features, How it works, FAQ) · auth-aware CTA (Sign in / Go to app) · "Join waitlist" button.

### Hero
- **Headline:** Forecasts your line cooks can trust.
- **Subhead:** Three forecasting models race on your sales data. The most accurate one ships — and it retrains itself when the world changes. Built for restaurant groups that can't afford to over-prep or run out.
- **Form:** Email input + "Join waitlist" button (source = "hero").
- **Preview:** Inline dashboard mockup — chip strip (business name, horizon, champion engine, WAPE), 7-day sparkline with a highlighted forecast point.

### Stats Strip
| Stat | Subline | Kicker |
|---|---|---|
| 3 engines compete | per business · per time horizon | champion/challenger |
| ~12% forecast error | 7-day horizon · Golden Spoon benchmark | WAPE |
| Auto-retrain at 20% drop | daily accuracy check, retrains on drift | drift-aware |

### Problem Section
- **Headline:** Most forecasting tools were built for retail. Not for restaurants.
- **Body:** Generic demand models can predict shampoo sales. They can't predict the night your patio fills up or a special gets 86'd. We train a forecast model for every menu, every location — and we never stop training.

### Features Grid (4 cards)
1. **Three engines compete for every forecast.** — Chronos-2, LightGBM, and a seasonal baseline race on rolling backtests. The most accurate one ships — per location, per time horizon. No vendor lock-in to a single algorithm. *(kicker: champion/challenger engine)*
2. **Models retrain themselves before you notice.** — Forecasts get checked against actuals daily. When accuracy drops 20% below baseline, the model retrains automatically. You see what changed in a clean audit log. *(kicker: drift-aware retraining)*
3. **A model tuned to your menu, not the average.** — Every business gets its own LightGBM model, fine-tuned on its sales history, menu mix, and seasonality. Multi-location groups get one per concept. *(kicker: per-business fine-tuning)*
4. **Prep sheets and orders, ready to ship.** — Forecasts flow into prep and purchase-order recommendations. Approve manually, set guardrails, or let it run on autopilot. You stay in control. *(kicker: ordering automation)*

### How It Works (3 steps)
1. **Plug in your sales history** — Upload a CSV or connect your POS. We onboard one business at a time so nothing breaks.
2. **Forecasts go live in days** — Models train per business. The champion engine runs nightly. You see accuracy per horizon and a live model leaderboard.
3. **Prep and ordering on rails** — Suggested orders land in your team's inbox. Approve, override, or auto-send. Manual + automated triggers, side by side.

### FAQ (5 items, independently expandable)
1. **How long until I get access?** — We're onboarding restaurant groups in waves. Early access typically lands within a few weeks of joining, with white-glove setup.
2. **What POS systems do you support?** — We're integration-agnostic on day one — you can upload sales history as a CSV. POS connectors roll out as customers ask for them.
3. **How do you know the forecasts are accurate?** — We track forecast error (WAPE, a standard accuracy metric) on every model, every day. Our current benchmark sits around 12% on a 7-day horizon. You'll see the same metrics in your dashboard.
4. **Can my group run multiple locations on one account?** — Yes — multi-tenancy is built in. Each location gets its own forecasting models, but you manage them as one group.
5. **What happens if a model goes wrong?** — Three safety nets: a challenger model takes over if it's more accurate, your model retrains itself when accuracy drifts, and you can override any forecast manually.

### Final CTA
- **Headline:** Get on the list.
- **Body:** We're onboarding restaurant groups in waves. Early access ships with white-glove setup.
- **Form:** Email input + "Join waitlist" button (source = "final_cta").

### Footer
© 2026 Restaurant Intelligence · Privacy · Terms · Contact (links are placeholders pointing to `#` until the legal pages exist)

## Copy Principles (applied throughout)

Per [[feedback-dual-audience-copy]]:
- Operator-first headlines, technical depth in body.
- Specific numbers (WAPE %, 20% drift threshold, 12% error) reassure both audiences.
- Technical names appear as "kicker" tags under cards, not as headlines.
- No acronyms in headlines; light context for acronyms in body (e.g., "forecast error (WAPE, a standard accuracy metric)").

## Error Handling

**Frontend waitlist form:**
- Pending: button shows spinner, input disabled
- Success (200): replace form with inline "You're on the list" state, no toast
- Validation error (422): inline error under input ("Enter a valid email")
- Rate limit (429): toast — "Looks like a lot of requests from your network. Try again in a bit."
- Server error (5xx): toast — "Couldn't submit right now. Please try again."
- Network failure: toast — "Couldn't reach the server. Check your connection."

**Backend:**
- Pydantic validation handles 422 automatically
- Rate-limit middleware handles 429
- Honeypot returns 200 silently (do not 4xx — bot signal)
- DB conflict on unique email → caught by `ON CONFLICT DO NOTHING`, returns 200 status: "joined"
- Missing `WAITLIST_IP_SALT` env at boot → service fails fast on startup

## Testing

### Backend (pytest)
**Unit:**
- `WaitlistEntry` model: email lowercasing, citext uniqueness, `ip_hash` determinism with the same salt.

**Integration (real Postgres):**
- `POST /api/v1/waitlist` happy path → row written, response `{"status": "joined"}`.
- Same email twice → second returns `{"status": "joined"}`, no duplicate row.
- Case-insensitive collision: `Test@Foo.com` then `test@foo.com` → one row.
- Invalid email → 422.
- Empty / missing body → 422.
- Rate limit (`RATE_LIMIT_DISABLED=0`): 6th submission from same IP within an hour → 429.
- Honeypot field populated → 200, no row written.
- IP / UA / referrer captured from headers, never from client body: set header in test, pass conflicting body field, assert header wins.

### Frontend (vitest + RTL)
- `waitlist-form.tsx`: submits, pending state, success state, error toast on 4xx/5xx, input disabled during submit.
- `marketing-nav.tsx`: renders "Sign in" with no session, "Go to app" when authed, renders logged-out shell during `loading` (no flash).
- `faq.tsx`: accordion expand/collapse, items expand independently.
- **No snapshot tests** on marketing copy (too brittle; copy will iterate).

### E2E (Playwright, against the live stack — see [[e2e-testing]])
- Cold visit to `/` → landing renders, hero visible, all sections in DOM.
- Submit waitlist from hero → inline success state appears.
- Submit waitlist from final CTA → inline success state appears.
- Submit duplicate email → still shows success copy (UI doesn't leak the "already joined" branch).
- Authed user (seeded dev account) visits `/` → "Go to app" visible in nav, clicks → lands on `/dashboard`.
- Accessibility smoke: keyboard tab through hero, form submittable via keyboard, focus visible.
- `RATE_LIMIT_DISABLED=1` set in test env (per existing pattern).

## Open Items / Follow-ups (post-launch)

- Admin view of waitlist entries (`GET /api/v1/admin/waitlist`, owner-role-gated, paginated).
- `/privacy`, `/terms` pages once legal copy exists; will live under the same `(marketing)` route group.
- Move "Contact" footer link to a real form.
- OG image — real brand asset.
- Decide whether to forward waitlist signups to a transactional-email provider for broadcast (out of scope today; the schema already preserves enough to export).

## References

- [[project-overview]] — platform context (champion/challenger, drift, multi-tenancy)
- [[auth-architecture]] — `useAuth` hook used by marketing-nav
- [[e2e-testing]] — Playwright harness conventions, `RATE_LIMIT_DISABLED` gotcha
- [[feedback-dual-audience-copy]] — copy principles applied throughout
