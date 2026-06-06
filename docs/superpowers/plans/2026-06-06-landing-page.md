# Landing Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the redirect at `/` with a comprehensive public marketing landing page that captures emails into a Postgres-backed waitlist, with auth-aware navigation that swaps "Sign in" for "Go to app" once a user is signed in.

**Architecture:** New backend `waitlist` module (model + migration + service + public POST endpoint) following the existing per-module convention in `apps/api/src/app/modules/`. New frontend route group `apps/web/src/app/(marketing)/` rendering server components by default, with three client islands: auth-aware nav, FAQ accordion, and the waitlist form. Anti-enumeration response design — `POST /api/v1/waitlist` always returns `{"status":"joined"}` regardless of duplicate.

**Tech Stack:** Backend FastAPI + SQLAlchemy + Alembic + pytest + the shared rate limiter in `apps/api/src/app/shared/rate_limit.py`. Frontend Next.js 15 App Router + React Server Components + Tailwind + existing shadcn primitives (`Button`, `Input`, `Label`, `Card`) + TanStack Query for the waitlist mutation + sonner for toasts + react-hook-form + zod for form validation. E2E: Playwright against the live stack.

**Spec:** `docs/superpowers/specs/2026-06-06-landing-page-design.md`

---

## Deliberate Deviations from the Spec

These are intentional — flagged here so the engineer knows the spec said one thing and the plan says another for good reason.

1. **Email column uses `String(254)` with always-lowercase-on-write instead of `citext`.** The test suite in `apps/api/tests/conftest.py` runs SQLite (`sqlite:///:memory:`) and `citext` is a Postgres-only extension. Lowercasing on the write path gives the same case-insensitive uniqueness semantics across both databases without forking schema between test and prod. The unique index sits on the (already-lowercase) string column.

2. **`WAITLIST_IP_SALT` lives in `Settings` with a development default and a startup fail-fast for `staging`/`production`.** This matches the existing `SECRET_KEY` and `S3_SECRET_KEY` pattern in `apps/api/src/app/main.py:49-64` — refuse to boot in non-dev environments if the value is still the dev default.

3. **Anti-enumeration response is `{"status":"joined"}` (literal).** The spec already locked this; calling it out so an engineer reading later doesn't add an `already_joined` branch back in.

---

## File Map

### Backend (`apps/api/`)

**Create:**
- `src/app/modules/waitlist/__init__.py` — package marker
- `src/app/modules/waitlist/models.py` — `WaitlistEntry` SQLAlchemy model
- `src/app/modules/waitlist/schemas.py` — `WaitlistCreateIn`, `WaitlistCreateOut`
- `src/app/modules/waitlist/service.py` — `WaitlistService` (normalize email, hash IP, insert-or-skip)
- `src/app/modules/waitlist/router.py` — `POST /waitlist` public endpoint
- `alembic/versions/<rev>_waitlist_entries.py` — migration creating the `waitlist_entries` table
- `tests/modules/waitlist/__init__.py`
- `tests/modules/waitlist/test_waitlist.py` — model unit, service unit, endpoint integration

**Modify:**
- `src/app/config.py` — add `waitlist_ip_salt` field
- `src/app/main.py:11-25` — register the new model import (alongside the other module model imports)
- `src/app/main.py:49-64` — extend the fail-fast block to refuse default salt in staging/prod
- `src/app/main.py:107-130` — include `waitlist_router` *without* the `protected` dependency (it's public, like `auth_router`)

### Frontend (`apps/web/`)

**Create:**
- `src/app/(marketing)/layout.tsx` — marketing chrome (nav above, footer below)
- `src/app/(marketing)/page.tsx` — landing page RSC, composes the section components in order
- `src/components/landing/marketing-nav.tsx` — auth-aware nav (client)
- `src/components/landing/marketing-footer.tsx` — footer (RSC)
- `src/components/landing/hero.tsx` — headline + subhead + form + preview (RSC)
- `src/components/landing/dashboard-preview.tsx` — inline SVG sparkline mock (RSC)
- `src/components/landing/stats-strip.tsx` — 3-stat strip (RSC)
- `src/components/landing/problem-section.tsx` — problem framing (RSC)
- `src/components/landing/features-grid.tsx` — 4-card grid (RSC)
- `src/components/landing/how-it-works.tsx` — 3-step strip (RSC)
- `src/components/landing/faq.tsx` — accordion (client, useState only)
- `src/components/landing/final-cta.tsx` — repeats the waitlist form on a dark band (RSC)
- `src/components/landing/waitlist-form.tsx` — the only network-touching client island
- `src/features/waitlist/api.ts` — typed API call via `apiFetch`
- `src/features/waitlist/hooks.ts` — `useJoinWaitlist` TanStack mutation
- `src/components/landing/__tests__/waitlist-form.test.tsx` — vitest + RTL
- `src/components/landing/__tests__/marketing-nav.test.tsx` — vitest + RTL
- `src/components/landing/__tests__/faq.test.tsx` — vitest + RTL
- `tests/e2e/landing.spec.ts` — Playwright

**Delete:**
- `src/app/page.tsx` — the existing redirect; the `(marketing)` group's `page.tsx` becomes the new `/` resolver.

---

## Task 1: Backend foundation — settings, IP-hash helper, package skeleton

**Files:**
- Create: `apps/api/src/app/modules/waitlist/__init__.py`
- Create: `apps/api/src/app/modules/waitlist/service.py` (helper only at this step)
- Create: `apps/api/tests/modules/waitlist/__init__.py`
- Create: `apps/api/tests/modules/waitlist/test_waitlist.py` (start with the ip-hash test)
- Modify: `apps/api/src/app/config.py`
- Modify: `apps/api/src/app/main.py:49-64`

- [ ] **Step 1: Add `waitlist_ip_salt` to `Settings`**

Edit `apps/api/src/app/config.py`. Add the field below `secret_key` (line 21):

```python
    # Waitlist: salt for SHA-256-hashing the visitor IP before persisting.
    # Treat it like SECRET_KEY — staging/prod must override the default at
    # startup (see app.main).
    waitlist_ip_salt: str = "change-me-waitlist-salt"
```

- [ ] **Step 2: Extend the startup fail-fast in `main.py`**

Edit `apps/api/src/app/main.py` at the existing `if settings.app_env in ("staging", "production"):` block (around line 49). Add this check alongside the `secret_key` and `s3_secret_key` ones:

```python
        if settings.waitlist_ip_salt == "change-me-waitlist-salt":
            raise RuntimeError(
                "WAITLIST_IP_SALT must be set when APP_ENV="
                f"{settings.app_env!r}. Refusing to start with the default "
                "development salt."
            )
```

- [ ] **Step 3: Create empty package files**

Create `apps/api/src/app/modules/waitlist/__init__.py` with no content.

Create `apps/api/tests/modules/waitlist/__init__.py` with no content.

- [ ] **Step 4: Write the failing test for the IP-hash helper**

Create `apps/api/tests/modules/waitlist/test_waitlist.py`:

```python
"""Unit + integration tests for the waitlist module."""
from __future__ import annotations

import os

# Make sure tests see a known salt before importing the service module.
os.environ.setdefault("WAITLIST_IP_SALT", "test-salt-do-not-use-in-prod")

import pytest

from app.modules.waitlist.service import hash_ip


def test_hash_ip_is_deterministic_with_same_salt():
    assert hash_ip("203.0.113.4") == hash_ip("203.0.113.4")


def test_hash_ip_changes_with_different_ips():
    assert hash_ip("203.0.113.4") != hash_ip("203.0.113.5")


def test_hash_ip_handles_none_as_unknown():
    # Caller passes through `request.client.host` which may be None.
    assert hash_ip(None) == hash_ip(None)
    assert hash_ip(None) != hash_ip("203.0.113.4")
```

- [ ] **Step 5: Run the test to verify it fails**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.waitlist.service'`.

- [ ] **Step 6: Implement the helper**

Create `apps/api/src/app/modules/waitlist/service.py`:

```python
"""
Waitlist persistence + IP hashing.

Visitors submitting the public waitlist form should not have their raw IP
stored — the address is PII and we never need it raw. Hashing with a
salted SHA-256 gives the same rate-limit / abuse-detection key without
holding the original value. The salt comes from settings so that two
deployments can't be cross-correlated by a leaked hash.
"""
from __future__ import annotations

import hashlib

from app.config import get_settings


def hash_ip(ip: str | None) -> str:
    """SHA-256(salt + ip). Returns a stable 64-char hex digest.

    Treats ``None`` (no client host on the request) as the literal string
    "unknown" so the digest is still well-formed.
    """
    raw = (ip or "unknown").encode("utf-8")
    salt = get_settings().waitlist_ip_salt.encode("utf-8")
    return hashlib.sha256(salt + raw).hexdigest()
```

- [ ] **Step 7: Run the test to verify it passes**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: PASS, 3 tests.

- [ ] **Step 8: Commit**

```bash
git add apps/api/src/app/config.py apps/api/src/app/main.py \
        apps/api/src/app/modules/waitlist/ apps/api/tests/modules/waitlist/
git commit -m "feat(waitlist): scaffolding — settings, ip-hash helper, package layout"
```

---

## Task 2: Backend — `WaitlistEntry` model

**Files:**
- Create: `apps/api/src/app/modules/waitlist/models.py`
- Modify: `apps/api/src/app/main.py:11-25` (register model import)
- Modify: `apps/api/tests/modules/waitlist/test_waitlist.py` (append model tests)

- [ ] **Step 1: Write failing tests for the model**

Append to `apps/api/tests/modules/waitlist/test_waitlist.py`:

```python
import uuid

from app.modules.waitlist.models import WaitlistEntry


def test_waitlist_entry_has_required_fields(db):
    entry = WaitlistEntry(
        email="ada@example.com",
        source="hero",
        referrer=None,
        user_agent=None,
        ip_hash="x" * 64,
    )
    db.add(entry)
    db.flush()
    assert isinstance(entry.id, uuid.UUID)
    assert entry.created_at is not None
    assert entry.email == "ada@example.com"


def test_waitlist_entry_unique_on_email(db):
    db.add(WaitlistEntry(email="dup@example.com", ip_hash="x" * 64))
    db.flush()
    db.add(WaitlistEntry(email="dup@example.com", ip_hash="y" * 64))
    with pytest.raises(Exception):
        db.flush()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.waitlist.models'`.

- [ ] **Step 3: Implement the model**

Create `apps/api/src/app/modules/waitlist/models.py`:

```python
"""
Waitlist entries — emails captured from the public marketing landing.

Why not `citext`: the test suite runs SQLite (see
``apps/api/tests/conftest.py``) where Postgres extensions don't exist.
We get the same case-insensitive uniqueness by always lowercasing the
email at the service layer (``WaitlistService.join``) before persist,
and indexing the column with a plain ``unique=True``. The DB only ever
sees one canonical form per address.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.shared.db_types import FlexibleUUID
from app.shared.timestamps import utcnow


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"

    id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), primary_key=True, default=uuid.uuid4
    )
    # Always lowercased + trimmed before insert. 254 = RFC 5321 max email length.
    email: Mapped[str] = mapped_column(
        String(254), nullable=False, unique=True, index=True
    )
    # Which form produced the submission — "hero" or "final_cta". Null is
    # tolerated for forward-compat (e.g., a future "join" page elsewhere).
    source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # ``document.referrer`` and ``user-agent`` truncated server-side. Both
    # are captured purely for abuse triage; never used for product logic.
    referrer: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # SHA-256(salt + ip). 64 hex chars. Never store the raw IP.
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
```

- [ ] **Step 4: Register the model import in `main.py`**

Edit `apps/api/src/app/main.py` near line 25 (the block of `import app.modules.*.models` lines). Add **before** `from app.config`:

```python
import app.modules.waitlist.models  # noqa: F401
```

Place it alphabetically with the others (between `users` and `weather`).

- [ ] **Step 5: Run the tests to verify they pass**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: PASS, 5 tests.

- [ ] **Step 6: Commit**

```bash
git add apps/api/src/app/modules/waitlist/models.py \
        apps/api/src/app/main.py \
        apps/api/tests/modules/waitlist/test_waitlist.py
git commit -m "feat(waitlist): add WaitlistEntry model with case-insensitive unique email"
```

---

## Task 3: Backend — Alembic migration for `waitlist_entries`

**Files:**
- Create: `apps/api/alembic/versions/<rev>_waitlist_entries.py`

- [ ] **Step 1: Generate a new migration revision**

Run: `cd apps/api && uv run alembic revision -m "waitlist_entries"`
Expected: stdout prints the path to the newly-created `apps/api/alembic/versions/<rev>_waitlist_entries.py`.

- [ ] **Step 2: Identify the current head revision**

Run: `cd apps/api && uv run alembic heads`
Expected: prints something like `d7c2f3e85b91 (head)`. Record this — it goes in `down_revision` of the new migration. (If `alembic revision` already filled it in, confirm it matches.)

- [ ] **Step 3: Replace the generated file with the real upgrade/downgrade**

Open the newly-created file in `apps/api/alembic/versions/`. Replace its contents:

```python
"""waitlist_entries

Revision ID: <KEEP-GENERATED-ID>
Revises: <THE-REVISION-FROM-STEP-2>
Create Date: 2026-06-06 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.shared import db_types

# revision identifiers, used by Alembic.
revision: str = "<KEEP-GENERATED-ID>"
down_revision: Union[str, Sequence[str], None] = "<THE-REVISION-FROM-STEP-2>"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the public waitlist email-capture table."""
    op.create_table(
        "waitlist_entries",
        sa.Column("id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=True),
        sa.Column("referrer", sa.String(length=1024), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_waitlist_entries_email"),
    )
    op.create_index(
        "ix_waitlist_entries_email",
        "waitlist_entries",
        ["email"],
    )
    op.create_index(
        "ix_waitlist_entries_ip_hash",
        "waitlist_entries",
        ["ip_hash"],
    )


def downgrade() -> None:
    op.drop_index("ix_waitlist_entries_ip_hash", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_email", table_name="waitlist_entries")
    op.drop_table("waitlist_entries")
```

Do **not** change the `revision:` ID — keep whatever `alembic revision` generated. Only fill in `down_revision` if Alembic didn't set it.

- [ ] **Step 4: Apply the migration locally**

Run: `cd apps/api && uv run alembic upgrade head`
Expected: log line ending in `Running upgrade ... -> <new-rev>, waitlist_entries`.

- [ ] **Step 5: Roll the migration back and forward to prove it's reversible**

Run: `cd apps/api && uv run alembic downgrade -1 && uv run alembic upgrade head`
Expected: both commands succeed without errors.

- [ ] **Step 6: Commit**

```bash
git add apps/api/alembic/versions/
git commit -m "feat(waitlist): alembic migration for waitlist_entries"
```

---

## Task 4: Backend — Pydantic schemas

**Files:**
- Create: `apps/api/src/app/modules/waitlist/schemas.py`

- [ ] **Step 1: Write the schemas**

Create `apps/api/src/app/modules/waitlist/schemas.py`:

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr


class WaitlistCreateIn(BaseModel):
    """Public POST body for joining the waitlist.

    ``company_phone`` is a honeypot — bots tend to fill every visible
    field, so a populated value is a high-confidence bot signal. The
    handler treats those submissions as silently-dropped successes so
    the bot can't probe for the field's purpose.
    """

    email: EmailStr
    source: Literal["hero", "final_cta"] | None = None
    company_phone: str | None = None


class WaitlistCreateOut(BaseModel):
    """Response is intentionally identical for new + duplicate emails so the
    endpoint can't be used to confirm whether an address is on the list."""

    status: Literal["joined"]
```

- [ ] **Step 2: Verify import in a python shell**

Run: `cd apps/api && uv run python -c "from app.modules.waitlist.schemas import WaitlistCreateIn, WaitlistCreateOut; print('ok')"`
Expected: prints `ok`.

- [ ] **Step 3: Commit**

```bash
git add apps/api/src/app/modules/waitlist/schemas.py
git commit -m "feat(waitlist): pydantic schemas for join endpoint"
```

---

## Task 5: Backend — `WaitlistService` (join with idempotency, honeypot, normalization)

**Files:**
- Modify: `apps/api/src/app/modules/waitlist/service.py` (extend with `WaitlistService`)
- Modify: `apps/api/tests/modules/waitlist/test_waitlist.py` (append service tests)

- [ ] **Step 1: Write failing tests for the service**

Append to `apps/api/tests/modules/waitlist/test_waitlist.py`:

```python
from app.modules.waitlist.service import WaitlistService


def test_join_creates_entry(db):
    svc = WaitlistService(db)
    entry = svc.join(
        email="Sam@Example.com",
        source="hero",
        referrer="https://twitter.com/x",
        user_agent="Mozilla/5.0",
        ip_address="203.0.113.4",
        honeypot=None,
    )
    db.flush()
    assert entry is not None
    # Always lowercased.
    assert entry.email == "sam@example.com"
    assert entry.source == "hero"
    assert entry.referrer == "https://twitter.com/x"
    assert entry.user_agent == "Mozilla/5.0"
    assert entry.ip_hash and len(entry.ip_hash) == 64


def test_join_is_idempotent_on_duplicate_email(db):
    svc = WaitlistService(db)
    first = svc.join(
        email="dupe@example.com", source="hero",
        referrer=None, user_agent=None, ip_address="203.0.113.4",
        honeypot=None,
    )
    db.flush()
    second = svc.join(
        email="DUPE@example.com", source="final_cta",
        referrer=None, user_agent=None, ip_address="203.0.113.5",
        honeypot=None,
    )
    db.flush()
    # Same row — duplicate did not insert.
    assert second is not None
    assert second.id == first.id
    # The first source wins; we never overwrite.
    assert second.source == "hero"


def test_join_silently_drops_honeypot(db):
    svc = WaitlistService(db)
    result = svc.join(
        email="bot@example.com", source="hero",
        referrer=None, user_agent=None, ip_address="203.0.113.4",
        honeypot="filled-by-bot",
    )
    db.flush()
    # Returns None (caller still responds 200) but no row was written.
    assert result is None
    from app.modules.waitlist.models import WaitlistEntry
    assert db.query(WaitlistEntry).count() == 0


def test_join_truncates_long_referrer_and_user_agent(db):
    svc = WaitlistService(db)
    entry = svc.join(
        email="long@example.com",
        source="hero",
        referrer="https://example.com/" + ("a" * 2000),
        user_agent="UA-" + ("b" * 1000),
        ip_address="203.0.113.4",
        honeypot=None,
    )
    db.flush()
    assert entry is not None
    assert len(entry.referrer) <= 1024
    assert len(entry.user_agent) <= 512
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py::test_join_creates_entry -v`
Expected: FAIL — `ImportError: cannot import name 'WaitlistService'`.

- [ ] **Step 3: Implement the service**

Append to `apps/api/src/app/modules/waitlist/service.py` (below the existing `hash_ip` helper):

```python
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.waitlist.models import WaitlistEntry


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _truncate(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value[:limit]


class WaitlistService:
    """One method (`join`) for the public POST endpoint.

    The endpoint always replies ``{"status": "joined"}`` whether the email
    is new or duplicate; this service returns ``None`` when nothing was
    persisted (duplicate or honeypot) so the caller can still respond 200
    without leaking the branch.
    """

    REFERRER_MAX = 1024
    USER_AGENT_MAX = 512

    def __init__(self, db: Session) -> None:
        self.db = db

    def join(
        self,
        *,
        email: str,
        source: str | None,
        referrer: str | None,
        user_agent: str | None,
        ip_address: str | None,
        honeypot: str | None,
    ) -> WaitlistEntry | None:
        """Insert a waitlist entry. Returns the row or None on no-op."""

        # Honeypot: silently drop. Don't even hash the IP — the row never
        # touches the DB so abuse-signal data isn't useful here.
        if honeypot:
            return None

        normalized = _normalize_email(email)

        # Idempotent: if the row already exists, return it. We do NOT
        # update referrer/source/etc. on duplicate — the first submission
        # wins, so a returning visitor can't overwrite their original
        # attribution.
        existing = self.db.scalar(
            select(WaitlistEntry).where(WaitlistEntry.email == normalized)
        )
        if existing is not None:
            return existing

        entry = WaitlistEntry(
            email=normalized,
            source=source,
            referrer=_truncate(referrer, self.REFERRER_MAX),
            user_agent=_truncate(user_agent, self.USER_AGENT_MAX),
            ip_hash=hash_ip(ip_address),
        )
        self.db.add(entry)
        return entry
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: PASS — all 9 tests so far.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/app/modules/waitlist/service.py \
        apps/api/tests/modules/waitlist/test_waitlist.py
git commit -m "feat(waitlist): service with idempotent join, honeypot drop, truncation"
```

---

## Task 6: Backend — public router + wire-up

**Files:**
- Create: `apps/api/src/app/modules/waitlist/router.py`
- Modify: `apps/api/src/app/main.py:107-130` (include router publicly)
- Modify: `apps/api/tests/modules/waitlist/test_waitlist.py` (append endpoint integration tests)

- [ ] **Step 1: Write failing integration tests for the endpoint**

Append to `apps/api/tests/modules/waitlist/test_waitlist.py`:

```python
def test_post_waitlist_returns_joined(client):
    r = client.post(
        "/api/v1/waitlist",
        json={"email": "new@example.com", "source": "hero"},
    )
    assert r.status_code == 200
    assert r.json() == {"status": "joined"}


def test_post_waitlist_duplicate_still_returns_joined(client):
    client.post("/api/v1/waitlist", json={"email": "x@example.com", "source": "hero"})
    r = client.post(
        "/api/v1/waitlist",
        json={"email": "X@Example.com", "source": "final_cta"},
    )
    assert r.status_code == 200
    assert r.json() == {"status": "joined"}


def test_post_waitlist_rejects_bad_email(client):
    r = client.post("/api/v1/waitlist", json={"email": "not-an-email"})
    assert r.status_code == 422


def test_post_waitlist_honeypot_returns_joined_no_row(client, db):
    from app.modules.waitlist.models import WaitlistEntry

    r = client.post(
        "/api/v1/waitlist",
        json={
            "email": "bot@example.com",
            "source": "hero",
            "company_phone": "filled-by-bot",
        },
    )
    assert r.status_code == 200
    assert r.json() == {"status": "joined"}
    assert db.query(WaitlistEntry).filter_by(email="bot@example.com").count() == 0


def test_post_waitlist_captures_headers_not_body(client, db):
    from app.modules.waitlist.models import WaitlistEntry

    # Client sends conflicting fields in the body; the endpoint must
    # ignore them and read from headers.
    r = client.post(
        "/api/v1/waitlist",
        json={
            "email": "headers@example.com",
            "source": "hero",
            # Attacker tries to spoof:
            "referrer": "https://attacker.example/spoofed",
            "user_agent": "spoofed-agent",
            "ip_address": "1.2.3.4",
        },
        headers={"User-Agent": "RealClient/1.0", "Referer": "https://real.example/"},
    )
    assert r.status_code == 200
    entry = db.query(WaitlistEntry).filter_by(email="headers@example.com").one()
    assert entry.user_agent == "RealClient/1.0"
    assert entry.referrer == "https://real.example/"


def test_post_waitlist_rate_limit(client, enable_rate_limit):
    # 5 per IP per hour — the 6th submission from the same IP must 429.
    for i in range(5):
        r = client.post(
            "/api/v1/waitlist", json={"email": f"u{i}@example.com"},
        )
        assert r.status_code == 200, r.text
    r = client.post("/api/v1/waitlist", json={"email": "u5@example.com"})
    assert r.status_code == 429
```

You will also need to make the `enable_rate_limit` fixture visible to this test file. Copy it from `apps/api/tests/shared/test_rate_limit.py:22-38` into `apps/api/tests/modules/waitlist/test_waitlist.py` (or, if a top-level `conftest.py` already provides it, skip this — verify by `grep -n "enable_rate_limit" apps/api/tests/conftest.py`).

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: FAIL — endpoint returns 404 (router not registered yet).

- [ ] **Step 3: Implement the router**

Create `apps/api/src/app/modules/waitlist/router.py`:

```python
"""Public waitlist endpoint.

Mounted *outside* the `protected` dependency block — like the auth
router — so unauthenticated visitors on the marketing page can submit.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.waitlist.schemas import WaitlistCreateIn, WaitlistCreateOut
from app.modules.waitlist.service import WaitlistService
from app.shared.rate_limit import client_ip, get_limiter

router = APIRouter(tags=["waitlist"])


@router.post("/waitlist", response_model=WaitlistCreateOut)
def join_waitlist(
    payload: WaitlistCreateIn,
    request: Request,
    db: Session = Depends(get_db),
) -> WaitlistCreateOut:
    """Capture an email into the waitlist.

    Response is intentionally identical for new + duplicate submissions so
    this endpoint can't be used as a "is X on the list" oracle.
    """

    ip = request.client.host if request.client else None

    # 5 submissions per IP per hour. The bcrypt-equivalent on rate
    # limiting — the database does the actual de-duplication, but capping
    # the rate makes scripted enumeration slow even if the attacker is
    # rotating only email, not IP.
    get_limiter().enforce(
        "waitlist.join.ip",
        client_ip(ip),
        limit=5,
        window_seconds=3600,
    )

    # Read attribution data from the server-trusted side. The client
    # cannot smuggle these in the body.
    referrer = request.headers.get("referer") or request.headers.get("referrer")
    user_agent = request.headers.get("user-agent")

    WaitlistService(db).join(
        email=payload.email,
        source=payload.source,
        referrer=referrer,
        user_agent=user_agent,
        ip_address=ip,
        honeypot=payload.company_phone,
    )
    db.commit()
    return WaitlistCreateOut(status="joined")
```

- [ ] **Step 4: Include the router in `main.py`**

Edit `apps/api/src/app/main.py`. In `create_app()`, after the auth router include (currently around line 113), add:

```python
    from app.modules.waitlist.router import router as waitlist_router

    # Public — same reasoning as auth_router. The marketing page hits
    # this endpoint before the visitor has any session.
    app.include_router(waitlist_router, prefix=prefix)
```

Place the import alphabetically near the others, but the `include_router` call must be **outside** the `protected` list (the public spot, alongside `auth_router`).

- [ ] **Step 5: Run the integration tests to verify they pass**

Run: `cd apps/api && uv run pytest tests/modules/waitlist/test_waitlist.py -v`
Expected: PASS — all tests including the rate-limit one.

- [ ] **Step 6: Run the full backend test suite to catch regressions**

Run: `cd apps/api && uv run pytest -q`
Expected: PASS; no other tests broken.

- [ ] **Step 7: Commit**

```bash
git add apps/api/src/app/modules/waitlist/router.py \
        apps/api/src/app/main.py \
        apps/api/tests/modules/waitlist/test_waitlist.py
git commit -m "feat(waitlist): public POST /waitlist endpoint with anti-enumeration response"
```

---

## Task 7: Frontend — feature module (`api.ts` + `hooks.ts`)

**Files:**
- Create: `apps/web/src/features/waitlist/api.ts`
- Create: `apps/web/src/features/waitlist/hooks.ts`

- [ ] **Step 1: Write the API call wrapper**

Create `apps/web/src/features/waitlist/api.ts`:

```typescript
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
```

- [ ] **Step 2: Write the TanStack mutation hook**

Create `apps/web/src/features/waitlist/hooks.ts`:

```typescript
"use client";

import { useMutation } from "@tanstack/react-query";

import { waitlistApi, type WaitlistJoinInput } from "./api";

export function useJoinWaitlist() {
  return useMutation({
    mutationFn: (payload: WaitlistJoinInput) => waitlistApi.join(payload),
  });
}
```

- [ ] **Step 3: Type-check**

Run: `cd apps/web && pnpm exec tsc --noEmit`
Expected: PASS (no type errors).

- [ ] **Step 4: Commit**

```bash
git add apps/web/src/features/waitlist/
git commit -m "feat(web): waitlist feature module (api + mutation hook)"
```

---

## Task 8: Frontend — `WaitlistForm` component + unit tests

**Files:**
- Create: `apps/web/src/components/landing/waitlist-form.tsx`
- Create: `apps/web/src/components/landing/__tests__/waitlist-form.test.tsx`

- [ ] **Step 1: Write the failing unit test**

Create `apps/web/src/components/landing/__tests__/waitlist-form.test.tsx`:

```tsx
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";

import { WaitlistForm } from "../waitlist-form";

vi.mock("@/lib/api/client", () => ({
  apiFetch: vi.fn(),
}));

import { apiFetch } from "@/lib/api/client";

function renderForm(props: { source: "hero" | "final_cta" }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <WaitlistForm source={props.source} />
    </QueryClientProvider>,
  );
}

describe("WaitlistForm", () => {
  beforeEach(() => {
    vi.mocked(apiFetch).mockReset();
  });

  it("submits the email and shows the success state", async () => {
    vi.mocked(apiFetch).mockResolvedValue({ status: "joined" });
    const user = userEvent.setup();
    renderForm({ source: "hero" });

    await user.type(screen.getByLabelText(/email/i), "ada@example.com");
    await user.click(screen.getByRole("button", { name: /join waitlist/i }));

    await waitFor(() =>
      expect(screen.getByText(/you're on the list/i)).toBeInTheDocument(),
    );
    expect(apiFetch).toHaveBeenCalledWith("/waitlist", {
      method: "POST",
      body: expect.objectContaining({
        email: "ada@example.com",
        source: "hero",
      }),
    });
  });

  it("shows an inline validation error on bad email", async () => {
    const user = userEvent.setup();
    renderForm({ source: "hero" });

    await user.type(screen.getByLabelText(/email/i), "not-an-email");
    await user.click(screen.getByRole("button", { name: /join waitlist/i }));

    expect(await screen.findByText(/enter a valid email/i)).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("includes the honeypot field but doesn't expose it to keyboard users", () => {
    renderForm({ source: "hero" });
    const honeypot = document.querySelector<HTMLInputElement>(
      'input[name="company_phone"]',
    );
    expect(honeypot).not.toBeNull();
    expect(honeypot!.tabIndex).toBe(-1);
    expect(honeypot!.getAttribute("aria-hidden")).toBe("true");
  });
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd apps/web && pnpm test waitlist-form`
Expected: FAIL — cannot resolve `../waitlist-form`.

- [ ] **Step 3: Implement the component**

Create `apps/web/src/components/landing/waitlist-form.tsx`:

```tsx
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
        <strong className="font-semibold">You're on the list.</strong> We'll be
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd apps/web && pnpm test waitlist-form`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/components/landing/waitlist-form.tsx \
        apps/web/src/components/landing/__tests__/waitlist-form.test.tsx
git commit -m "feat(web): waitlist form with validation, honeypot, success state"
```

---

## Task 9: Frontend — `MarketingNav` (auth-aware) + unit tests

**Files:**
- Create: `apps/web/src/components/landing/marketing-nav.tsx`
- Create: `apps/web/src/components/landing/__tests__/marketing-nav.test.tsx`

- [ ] **Step 1: Write failing tests**

Create `apps/web/src/components/landing/__tests__/marketing-nav.test.tsx`:

```tsx
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MarketingNav } from "../marketing-nav";

vi.mock("@/lib/auth/use-auth", () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from "@/lib/auth/use-auth";

function withProviders(node: React.ReactNode) {
  const client = new QueryClient();
  return <QueryClientProvider client={client}>{node}</QueryClientProvider>;
}

describe("MarketingNav", () => {
  it("renders 'Sign in' and 'Join waitlist' for logged-out visitors", () => {
    vi.mocked(useAuth).mockReturnValue({
      session: null,
      loading: false,
    } as ReturnType<typeof useAuth>);

    render(withProviders(<MarketingNav />));

    expect(screen.getByRole("link", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /join waitlist/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /go to app/i })).not.toBeInTheDocument();
  });

  it("renders 'Go to app' once a session is resolved", () => {
    vi.mocked(useAuth).mockReturnValue({
      session: { userId: "u1", email: "x@y.com" },
      loading: false,
    } as unknown as ReturnType<typeof useAuth>);

    render(withProviders(<MarketingNav />));

    expect(screen.getByRole("link", { name: /go to app/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /sign in/i })).not.toBeInTheDocument();
  });

  it("during initial loading shows the logged-out shell (no flash)", () => {
    vi.mocked(useAuth).mockReturnValue({
      session: null,
      loading: true,
    } as ReturnType<typeof useAuth>);

    render(withProviders(<MarketingNav />));

    // During load, we render the logged-out CTA. Once auth resolves to a
    // session, the second render swaps to 'Go to app'. We intentionally
    // never render 'Go to app' speculatively.
    expect(screen.getByRole("link", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /go to app/i })).not.toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd apps/web && pnpm test marketing-nav`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the component**

Create `apps/web/src/components/landing/marketing-nav.tsx`:

```tsx
"use client";

import Link from "next/link";
import { ChefHat } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth/use-auth";

export function MarketingNav() {
  const { session, loading } = useAuth();
  // During initial load, render the logged-out shell. Once the session
  // resolves, swap in 'Go to app'. Rendering the authed CTA
  // speculatively would cause a visible flash for logged-out visitors,
  // who are the audience here.
  const showAppLink = !loading && session;

  return (
    <header className="sticky top-0 z-30 w-full border-b border-slate-200/80 bg-white/80 backdrop-blur">
      <nav className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2">
          <span className="grid h-7 w-7 place-items-center rounded-md bg-gradient-to-br from-indigo-500 to-cyan-500 text-white shadow-sm">
            <ChefHat className="h-4 w-4" />
          </span>
          <span className="text-sm font-semibold tracking-tight">
            Restaurant&nbsp;Intelligence
          </span>
        </Link>

        <div className="hidden items-center gap-7 text-sm text-slate-600 md:flex">
          <a href="#features" className="hover:text-slate-900">Features</a>
          <a href="#how-it-works" className="hover:text-slate-900">How it works</a>
          <a href="#faq" className="hover:text-slate-900">FAQ</a>
        </div>

        <div className="flex items-center gap-3">
          {showAppLink ? (
            <Button asChild size="sm">
              <Link href="/dashboard">Go to app</Link>
            </Button>
          ) : (
            <>
              <Link
                href="/sign-in"
                className="text-sm text-slate-700 hover:text-slate-900"
              >
                Sign in
              </Link>
              <Button asChild size="sm">
                <Link href="#waitlist">Join waitlist</Link>
              </Button>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd apps/web && pnpm test marketing-nav`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/components/landing/marketing-nav.tsx \
        apps/web/src/components/landing/__tests__/marketing-nav.test.tsx
git commit -m "feat(web): auth-aware marketing nav"
```

---

## Task 10: Frontend — `MarketingFooter`

**Files:**
- Create: `apps/web/src/components/landing/marketing-footer.tsx`

- [ ] **Step 1: Implement the footer**

Create `apps/web/src/components/landing/marketing-footer.tsx`:

```tsx
import Link from "next/link";

export function MarketingFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 px-6 py-8 text-sm text-slate-500 sm:flex-row sm:items-center">
        <div>© 2026 Restaurant Intelligence</div>
        <div className="flex items-center gap-6">
          {/*
            Pointing to '#' until the legal pages are written — same
            pattern as a coming-soon storefront. Replace with real
            routes when those pages land.
          */}
          <Link href="#" className="hover:text-slate-700">Privacy</Link>
          <Link href="#" className="hover:text-slate-700">Terms</Link>
          <Link href="#" className="hover:text-slate-700">Contact</Link>
        </div>
      </div>
    </footer>
  );
}
```

- [ ] **Step 2: Type-check**

Run: `cd apps/web && pnpm exec tsc --noEmit`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add apps/web/src/components/landing/marketing-footer.tsx
git commit -m "feat(web): marketing footer"
```

---

## Task 11: Frontend — `Hero` + `DashboardPreview`

**Files:**
- Create: `apps/web/src/components/landing/dashboard-preview.tsx`
- Create: `apps/web/src/components/landing/hero.tsx`

- [ ] **Step 1: Implement the inline-SVG dashboard preview**

Create `apps/web/src/components/landing/dashboard-preview.tsx`:

```tsx
export function DashboardPreview() {
  return (
    <div
      aria-hidden
      className="rounded-2xl border border-slate-200 bg-white p-3 shadow-xl shadow-slate-900/5"
    >
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
          Golden Spoon · 7-day
        </span>
        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
          LightGBM (champion)
        </span>
        <span className="ml-auto rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
          WAPE 11.8%
        </span>
      </div>
      <svg viewBox="0 0 700 140" preserveAspectRatio="none" className="block h-32 w-full">
        <defs>
          <linearGradient id="hero-area" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#6366f1" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#6366f1" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path
          d="M0,110 L40,100 L80,105 L120,82 L160,90 L200,62 L240,72 L280,46 L320,56 L360,32 L400,40 L440,22 L480,30 L520,14 L560,20 L600,8 L640,12 L680,6 L700,4 L700,140 L0,140 Z"
          fill="url(#hero-area)"
        />
        <path
          d="M0,110 L40,100 L80,105 L120,82 L160,90 L200,62 L240,72 L280,46 L320,56 L360,32 L400,40 L440,22 L480,30 L520,14 L560,20 L600,8 L640,12 L680,6 L700,4"
          stroke="#6366f1"
          strokeWidth="2"
          fill="none"
        />
        <circle cx="520" cy="14" r="5" fill="#06b6d4" />
      </svg>
    </div>
  );
}
```

- [ ] **Step 2: Implement the hero**

Create `apps/web/src/components/landing/hero.tsx`:

```tsx
import { DashboardPreview } from "./dashboard-preview";
import { WaitlistForm } from "./waitlist-form";

export function Hero() {
  return (
    <section
      id="waitlist"
      className="relative overflow-hidden bg-gradient-to-b from-slate-50 to-white"
    >
      <div className="mx-auto grid max-w-6xl gap-12 px-6 pt-16 pb-20 md:grid-cols-12 md:pt-24">
        <div className="md:col-span-7">
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 md:text-5xl">
            Forecasts your line cooks can trust.
          </h1>
          <p className="mt-5 max-w-xl text-base text-slate-600 md:text-lg">
            Three forecasting models race on your sales data. The most
            accurate one ships — and it retrains itself when the world
            changes. Built for restaurant groups that can't afford to
            over-prep or run out.
          </p>
          <div className="mt-7">
            <WaitlistForm source="hero" />
          </div>
        </div>
        <div className="md:col-span-5">
          <DashboardPreview />
        </div>
      </div>
    </section>
  );
}
```

- [ ] **Step 3: Type-check**

Run: `cd apps/web && pnpm exec tsc --noEmit`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add apps/web/src/components/landing/dashboard-preview.tsx \
        apps/web/src/components/landing/hero.tsx
git commit -m "feat(web): hero section with dashboard preview"
```

---

## Task 12: Frontend — `StatsStrip`

**Files:**
- Create: `apps/web/src/components/landing/stats-strip.tsx`

- [ ] **Step 1: Implement**

Create `apps/web/src/components/landing/stats-strip.tsx`:

```tsx
const STATS = [
  {
    value: "3 engines compete",
    detail: "per business · per time horizon",
    kicker: "champion/challenger",
  },
  {
    value: "~12% forecast error",
    detail: "7-day horizon · Golden Spoon benchmark",
    kicker: "WAPE",
  },
  {
    value: "Auto-retrain at 20% drop",
    detail: "daily accuracy check, retrains on drift",
    kicker: "drift-aware",
  },
];

export function StatsStrip() {
  return (
    <section className="border-y border-slate-200 bg-white">
      <div className="mx-auto grid max-w-6xl gap-8 px-6 py-12 md:grid-cols-3">
        {STATS.map((s) => (
          <div key={s.kicker} className="border-l-2 border-indigo-500 pl-5">
            <div className="text-xl font-semibold tracking-tight text-slate-900">
              {s.value}
            </div>
            <div className="mt-1 text-sm leading-relaxed text-slate-500">
              {s.detail}
            </div>
            <div className="mt-2 font-mono text-xs uppercase tracking-wider text-indigo-600">
              {s.kicker}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/web/src/components/landing/stats-strip.tsx
git commit -m "feat(web): stats strip"
```

---

## Task 13: Frontend — `ProblemSection`

**Files:**
- Create: `apps/web/src/components/landing/problem-section.tsx`

- [ ] **Step 1: Implement**

Create `apps/web/src/components/landing/problem-section.tsx`:

```tsx
export function ProblemSection() {
  return (
    <section className="bg-slate-50">
      <div className="mx-auto max-w-3xl px-6 py-16 text-center md:py-20">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 md:text-3xl">
          Most forecasting tools were built for retail. Not for restaurants.
        </h2>
        <p className="mt-5 text-base leading-relaxed text-slate-600 md:text-lg">
          Generic demand models can predict shampoo sales. They can't
          predict the night your patio fills up or a special gets 86'd.
          We train a forecast model for every menu, every location — and
          we never stop training.
        </p>
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/web/src/components/landing/problem-section.tsx
git commit -m "feat(web): problem section"
```

---

## Task 14: Frontend — `FeaturesGrid`

**Files:**
- Create: `apps/web/src/components/landing/features-grid.tsx`

- [ ] **Step 1: Implement**

Create `apps/web/src/components/landing/features-grid.tsx`:

```tsx
import { Zap, TrendingUp, Brain, PackageCheck } from "lucide-react";

const FEATURES = [
  {
    icon: Zap,
    title: "Three engines compete for every forecast.",
    body: "Chronos-2, LightGBM, and a seasonal baseline race on rolling backtests. The most accurate one ships — per location, per time horizon. No vendor lock-in to a single algorithm.",
    kicker: "champion/challenger engine",
  },
  {
    icon: TrendingUp,
    title: "Models retrain themselves before you notice.",
    body: "Forecasts get checked against actuals daily. When accuracy drops 20% below baseline, the model retrains automatically. You see what changed in a clean audit log.",
    kicker: "drift-aware retraining",
  },
  {
    icon: Brain,
    title: "A model tuned to your menu, not the average.",
    body: "Every business gets its own LightGBM model, fine-tuned on its sales history, menu mix, and seasonality. Multi-location groups get one per concept.",
    kicker: "per-business fine-tuning",
  },
  {
    icon: PackageCheck,
    title: "Prep sheets and orders, ready to ship.",
    body: "Forecasts flow into prep and purchase-order recommendations. Approve manually, set guardrails, or let it run on autopilot. You stay in control.",
    kicker: "ordering automation",
  },
];

export function FeaturesGrid() {
  return (
    <section id="features" className="bg-white">
      <div className="mx-auto max-w-6xl px-6 py-20">
        <div className="mb-12 text-center">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900">
            What's inside
          </h2>
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, body, kicker }) => (
            <article
              key={kicker}
              className="rounded-2xl border border-slate-200 bg-white p-7 transition-shadow hover:shadow-md"
            >
              <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                {body}
              </p>
              <span className="mt-4 inline-block rounded-full bg-indigo-50 px-3 py-1 font-mono text-[11px] text-indigo-600">
                {kicker}
              </span>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/web/src/components/landing/features-grid.tsx
git commit -m "feat(web): features grid (4 cards)"
```

---

## Task 15: Frontend — `HowItWorks`

**Files:**
- Create: `apps/web/src/components/landing/how-it-works.tsx`

- [ ] **Step 1: Implement**

Create `apps/web/src/components/landing/how-it-works.tsx`:

```tsx
const STEPS = [
  {
    n: "01",
    title: "Plug in your sales history",
    body: "Upload a CSV or connect your POS. We onboard one business at a time so nothing breaks.",
  },
  {
    n: "02",
    title: "Forecasts go live in days",
    body: "Models train per business. The champion engine runs nightly. You see accuracy per horizon and a live model leaderboard.",
  },
  {
    n: "03",
    title: "Prep and ordering on rails",
    body: "Suggested orders land in your team's inbox. Approve, override, or auto-send. Manual + automated triggers, side by side.",
  },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" className="bg-slate-50">
      <div className="mx-auto max-w-6xl px-6 py-20">
        <div className="mb-12 text-center">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900">
            How it works
          </h2>
        </div>
        <div className="grid gap-8 md:grid-cols-3">
          {STEPS.map((s) => (
            <div key={s.n} className="border-t-2 border-slate-900 pt-5">
              <div className="font-mono text-xs tracking-widest text-indigo-600">
                {s.n}
              </div>
              <h3 className="mt-2 text-lg font-semibold text-slate-900">
                {s.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                {s.body}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/web/src/components/landing/how-it-works.tsx
git commit -m "feat(web): how-it-works strip"
```

---

## Task 16: Frontend — `FAQ` (client) + unit tests

**Files:**
- Create: `apps/web/src/components/landing/faq.tsx`
- Create: `apps/web/src/components/landing/__tests__/faq.test.tsx`

- [ ] **Step 1: Write failing tests**

Create `apps/web/src/components/landing/__tests__/faq.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { FAQ } from "../faq";

describe("FAQ", () => {
  it("renders all questions collapsed by default", () => {
    render(<FAQ />);
    const buttons = screen.getAllByRole("button", { expanded: false });
    expect(buttons.length).toBeGreaterThanOrEqual(5);
  });

  it("expands an item on click and keeps it independent of the others", async () => {
    const user = userEvent.setup();
    render(<FAQ />);
    const first = screen.getAllByRole("button")[0];
    const second = screen.getAllByRole("button")[1];

    await user.click(first);
    expect(first).toHaveAttribute("aria-expanded", "true");
    expect(second).toHaveAttribute("aria-expanded", "false");

    await user.click(second);
    // Independent — opening the second one does NOT close the first.
    expect(first).toHaveAttribute("aria-expanded", "true");
    expect(second).toHaveAttribute("aria-expanded", "true");
  });
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd apps/web && pnpm test faq`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the component**

Create `apps/web/src/components/landing/faq.tsx`:

```tsx
"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";

const ITEMS = [
  {
    q: "How long until I get access?",
    a: "We're onboarding restaurant groups in waves. Early access typically lands within a few weeks of joining, with white-glove setup.",
  },
  {
    q: "What POS systems do you support?",
    a: "We're integration-agnostic on day one — you can upload sales history as a CSV. POS connectors roll out as customers ask for them.",
  },
  {
    q: "How do you know the forecasts are accurate?",
    a: "We track forecast error (WAPE, a standard accuracy metric) on every model, every day. Our current benchmark sits around 12% on a 7-day horizon. You'll see the same metrics in your dashboard.",
  },
  {
    q: "Can my group run multiple locations on one account?",
    a: "Yes — multi-tenancy is built in. Each location gets its own forecasting models, but you manage them as one group.",
  },
  {
    q: "What happens if a model goes wrong?",
    a: "Three safety nets: a challenger model takes over if it's more accurate, your model retrains itself when accuracy drifts, and you can override any forecast manually.",
  },
];

export function FAQ() {
  // Per the spec: items expand independently — a Set, not a single index.
  const [open, setOpen] = useState<Set<number>>(new Set());
  const toggle = (i: number) => {
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  };

  return (
    <section id="faq" className="bg-white">
      <div className="mx-auto max-w-3xl px-6 py-20">
        <h2 className="mb-10 text-center text-3xl font-bold tracking-tight text-slate-900">
          Frequently asked
        </h2>
        <div className="space-y-3">
          {ITEMS.map((item, i) => {
            const isOpen = open.has(i);
            return (
              <div
                key={item.q}
                className="overflow-hidden rounded-xl border border-slate-200 bg-white"
              >
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={`faq-panel-${i}`}
                  onClick={() => toggle(i)}
                  className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-medium text-slate-900 transition hover:bg-slate-50"
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${isOpen ? "rotate-180" : ""}`}
                    aria-hidden
                  />
                </button>
                {isOpen && (
                  <div
                    id={`faq-panel-${i}`}
                    role="region"
                    className="border-t border-slate-100 px-5 py-4 text-sm leading-relaxed text-slate-600"
                  >
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd apps/web && pnpm test faq`
Expected: PASS, 2 tests.

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/components/landing/faq.tsx \
        apps/web/src/components/landing/__tests__/faq.test.tsx
git commit -m "feat(web): FAQ accordion with independent items"
```

---

## Task 17: Frontend — `FinalCta`

**Files:**
- Create: `apps/web/src/components/landing/final-cta.tsx`

- [ ] **Step 1: Implement**

Create `apps/web/src/components/landing/final-cta.tsx`:

```tsx
import { WaitlistForm } from "./waitlist-form";

export function FinalCta() {
  return (
    <section className="bg-white">
      <div className="mx-auto max-w-6xl px-6 pb-24">
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 to-slate-800 px-8 py-16 text-center text-white shadow-xl">
          <h2 className="text-3xl font-bold tracking-tight md:text-4xl">
            Get on the list.
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-base text-slate-300">
            We're onboarding restaurant groups in waves. Early access ships
            with white-glove setup.
          </p>
          <div className="mt-8 flex justify-center">
            <WaitlistForm source="final_cta" tone="dark" />
          </div>
        </div>
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/web/src/components/landing/final-cta.tsx
git commit -m "feat(web): final CTA band"
```

---

## Task 18: Frontend — marketing layout, page composition, delete old root page

**Files:**
- Create: `apps/web/src/app/(marketing)/layout.tsx`
- Create: `apps/web/src/app/(marketing)/page.tsx`
- Delete: `apps/web/src/app/page.tsx`

- [ ] **Step 1: Create the marketing layout**

Create `apps/web/src/app/(marketing)/layout.tsx`:

```tsx
import type { ReactNode } from "react";

import { MarketingFooter } from "@/components/landing/marketing-footer";
import { MarketingNav } from "@/components/landing/marketing-nav";

export default function MarketingLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900 antialiased">
      <MarketingNav />
      <main className="flex-1">{children}</main>
      <MarketingFooter />
    </div>
  );
}
```

- [ ] **Step 2: Create the landing page**

Create `apps/web/src/app/(marketing)/page.tsx`:

```tsx
import type { Metadata } from "next";

import { FAQ } from "@/components/landing/faq";
import { FeaturesGrid } from "@/components/landing/features-grid";
import { FinalCta } from "@/components/landing/final-cta";
import { Hero } from "@/components/landing/hero";
import { HowItWorks } from "@/components/landing/how-it-works";
import { ProblemSection } from "@/components/landing/problem-section";
import { StatsStrip } from "@/components/landing/stats-strip";

export const metadata: Metadata = {
  title: "Restaurant Intelligence — Forecasts your line cooks can trust",
  description:
    "Champion/challenger forecasting plus drift-aware retraining, in a single dashboard. Built for restaurant groups who can't afford to over-prep or run out.",
  robots: { index: true, follow: true },
};

export default function LandingPage() {
  return (
    <>
      <Hero />
      <StatsStrip />
      <ProblemSection />
      <FeaturesGrid />
      <HowItWorks />
      <FAQ />
      <FinalCta />
    </>
  );
}
```

- [ ] **Step 3: Delete the old redirect root page**

Run: `git rm apps/web/src/app/page.tsx`

(Use `git rm` so the deletion is also staged for the commit at step 6.) The `(marketing)/page.tsx` becomes the new `/` resolver because route groups don't affect the URL.

- [ ] **Step 4: Verify the build compiles**

Run: `cd apps/web && pnpm exec tsc --noEmit`
Expected: PASS — no type errors.

Run: `cd apps/web && pnpm build`
Expected: builds cleanly; the build output lists `/` as a route owned by the marketing group.

- [ ] **Step 5: Smoke-check in the browser**

Start the dev server: `cd apps/web && pnpm dev` (or the project's `docker compose up` if backend is also needed for the form).

Visit `http://localhost:3000/` — confirm:
- Nav renders with "Sign in" + "Join waitlist" (logged out)
- Hero, stats, problem, features, how-it-works, FAQ, final CTA, footer all visible in order
- FAQ items expand/collapse independently

- [ ] **Step 6: Commit**

```bash
git add apps/web/src/app/\(marketing\)/
git commit -m "feat(web): landing page at / via (marketing) route group"
```

(`page.tsx` deletion was already staged in step 3 via `git rm`.)

---

## Task 19: Playwright E2E — `landing.spec.ts`

**Files:**
- Create: `apps/web/tests/e2e/landing.spec.ts`

- [ ] **Step 1: Write the E2E spec**

Create `apps/web/tests/e2e/landing.spec.ts`:

```typescript
/**
 * Landing page E2E.
 *
 * Verifies the public marketing surface at `/`:
 *   1. Cold visit renders all sections.
 *   2. Submitting the hero waitlist form shows the success state inline.
 *   3. Submitting the final-CTA waitlist form shows the success state inline.
 *   4. Duplicate emails still see the success copy (the UI cannot leak
 *      whether the address was new).
 *   5. An authenticated user sees "Go to app" in the nav and clicking
 *      lands them on /dashboard.
 *
 * The waitlist POST is hit live against the API; `RATE_LIMIT_DISABLED=1`
 * is already set in the E2E env (per docs/e2e-testing.md), so a single
 * machine running the suite doesn't trip the per-IP cap.
 */
import { expect, test } from "@playwright/test";

import { randomEmail, signIn, signUp } from "./helpers";

test("logged-out visitor sees all landing sections", async ({ page }) => {
  await page.goto("/");

  // Nav
  await expect(page.getByRole("link", { name: /sign in/i })).toBeVisible();
  await expect(page.getByRole("link", { name: /join waitlist/i })).toBeVisible();

  // Hero
  await expect(
    page.getByRole("heading", { name: /forecasts your line cooks can trust/i }),
  ).toBeVisible();

  // Each labeled section is in the DOM.
  await expect(page.locator("#features")).toBeVisible();
  await expect(page.locator("#how-it-works")).toBeVisible();
  await expect(page.locator("#faq")).toBeVisible();

  // Footer
  await expect(page.getByText(/© 2026 Restaurant Intelligence/)).toBeVisible();
});

test("submitting the hero waitlist form shows success inline", async ({ page }) => {
  await page.goto("/");

  const email = randomEmail("hero-wl");
  // The hero form is the first one on the page.
  const heroForm = page.locator("section#waitlist form").first();
  await heroForm.getByLabel(/email/i).fill(email);
  await heroForm.getByRole("button", { name: /join waitlist/i }).click();

  await expect(page.getByText(/you're on the list/i).first()).toBeVisible();
});

test("submitting the final-CTA waitlist form shows success inline", async ({ page }) => {
  await page.goto("/");

  const email = randomEmail("final-wl");
  // Scroll the final CTA into view, then submit *its* form.
  const finalCtaSection = page.getByRole("heading", { name: /get on the list/i });
  await finalCtaSection.scrollIntoViewIfNeeded();
  const finalForm = page.locator("section").filter({ hasText: /get on the list/i }).locator("form");
  await finalForm.getByLabel(/email/i).fill(email);
  await finalForm.getByRole("button", { name: /join waitlist/i }).click();

  await expect(page.getByText(/you're on the list/i)).toBeVisible();
});

test("duplicate email submission still shows success copy", async ({ page }) => {
  await page.goto("/");
  const email = randomEmail("dup-wl");

  const heroForm = page.locator("section#waitlist form").first();
  await heroForm.getByLabel(/email/i).fill(email);
  await heroForm.getByRole("button", { name: /join waitlist/i }).click();
  await expect(page.getByText(/you're on the list/i)).toBeVisible();

  // Resubmit with the same email — fresh page load.
  await page.goto("/");
  const heroForm2 = page.locator("section#waitlist form").first();
  await heroForm2.getByLabel(/email/i).fill(email);
  await heroForm2.getByRole("button", { name: /join waitlist/i }).click();
  // Same UI — the duplicate branch must not leak.
  await expect(page.getByText(/you're on the list/i)).toBeVisible();
});

test("authenticated user sees 'Go to app' in nav and it routes to /dashboard", async ({ page }) => {
  const email = randomEmail("landing-auth");
  const password = "test-password-12345";
  await signUp(page, { email, password, fullName: "Landing Auth" });
  // After sign-up, helper lands on /dashboard; navigate to / explicitly.
  await page.goto("/");

  const goToApp = page.getByRole("link", { name: /go to app/i });
  await expect(goToApp).toBeVisible();
  await expect(page.getByRole("link", { name: /^sign in$/i })).toHaveCount(0);
  await goToApp.click();
  await expect(page).toHaveURL(/\/dashboard/);
});

test("hero waitlist form is keyboard-submittable", async ({ page }) => {
  await page.goto("/");

  const heroForm = page.locator("section#waitlist form").first();
  const emailInput = heroForm.getByLabel(/email/i);
  await emailInput.focus();
  await page.keyboard.type(randomEmail("kbd"));
  // Enter inside the input must submit the form — no mouse used.
  await page.keyboard.press("Enter");

  await expect(page.getByText(/you're on the list/i).first()).toBeVisible();
});
```

The `signIn`, `signUp`, and `randomEmail` helpers already exist in `apps/web/tests/e2e/helpers.ts` per `auth.spec.ts:18,29`. If a helper isn't present (verify with `grep -n "export" apps/web/tests/e2e/helpers.ts`), inline the minimal sign-up steps from `auth.spec.ts:21-32` instead.

- [ ] **Step 2: Run the E2E suite**

Per [[e2e-testing]] — start the stack first if it isn't already:

```bash
RATE_LIMIT_DISABLED=1 docker compose up -d
```

Then:

```bash
cd apps/web && pnpm exec playwright test tests/e2e/landing.spec.ts
```

Expected: 5 tests PASS.

- [ ] **Step 3: Run the full E2E suite to catch regressions**

Run: `cd apps/web && pnpm exec playwright test`
Expected: PASS; no other specs broken by the new `/` route.

- [ ] **Step 4: Commit**

```bash
git add apps/web/tests/e2e/landing.spec.ts
git commit -m "test(e2e): landing page sections, waitlist submit, auth-aware nav"
```

---

## Final Verification

- [ ] **Backend full test suite**

Run: `cd apps/api && uv run pytest -q`
Expected: PASS.

- [ ] **Frontend type-check + unit tests**

Run: `cd apps/web && pnpm exec tsc --noEmit && pnpm test`
Expected: PASS.

- [ ] **Frontend build**

Run: `cd apps/web && pnpm build`
Expected: PASS; `/` listed in the route manifest.

- [ ] **E2E**

Run: `cd apps/web && pnpm exec playwright test`
Expected: PASS.

- [ ] **Manual visual QA**

Visit the page in a real browser at a few widths (mobile, tablet, desktop). Confirm:
- Nav doesn't collapse awkwardly at narrow widths
- Hero stacks cleanly on mobile
- Feature cards reflow to one column on mobile
- Waitlist form input + button stack on mobile

- [ ] **Commit any tiny fixes from manual QA**

If anything required CSS adjustments during QA, commit as `fix(web): landing responsive tweaks` or similar.

---

## Notes on Style and Conventions Used

These are existing patterns in the repo; the plan reuses them without restating them in each task to keep tasks short:

- **Backend module layout:** `apps/api/src/app/modules/<name>/{models.py, schemas.py, service.py, router.py}` — same shape as `auth`, `members`, `users`.
- **UUID primary keys:** `db_types.FlexibleUUID()` — defined in `apps/api/src/app/shared/db_types.py`.
- **UTC timestamps:** `from app.shared.timestamps import utcnow`.
- **Errors:** `RateLimitedError`, `ValidationError` from `app.exceptions`. The exception handlers in `main.py` convert them to the right HTTP status.
- **Rate limiter:** `get_limiter().enforce("scope.dotted.name", client_ip(request.client.host), limit=N, window_seconds=S)`.
- **Frontend forms:** `react-hook-form` + `zod` + `@hookform/resolvers/zod` + shadcn `Button`/`Input`/`Label`. See `apps/web/src/app/(auth)/sign-in/page.tsx` for the canonical pattern.
- **Frontend API client:** `apiFetch` from `@/lib/api/client`. Never call `fetch` directly from a component.
- **Frontend mutations:** `useMutation` from `@tanstack/react-query`, wrapped in a feature `hooks.ts` file.
- **Toasts:** `import { toast } from "sonner"` — already wired up at the app level.
- **E2E helpers:** `apps/web/tests/e2e/helpers.ts` provides `randomEmail`, `signUp`, `signIn`.
