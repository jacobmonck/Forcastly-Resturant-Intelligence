#!/usr/bin/env python3
"""
Seed (and self-heal) the development user.

Run from inside the api container:

    docker compose exec api /app/.venv/bin/python scripts/seed_dev_user.py

Idempotent behaviour:

  - creates ``dev@example.com`` / ``dev12345`` (no superuser flag — tenant
    isolation must apply to this user too, or it would mask access bugs)
  - grants owner membership only on businesses that currently have **no**
    active members (i.e. the seeded test tenants right after
    ``generate_sample_data.py``)
  - **revokes** any existing dev-user membership on a business where other
    active members exist. This cleans up the earlier buggy behaviour
    where the dev user was auto-added to every business, including ones
    created by signed-up users.
  - downgrades ``is_superuser`` to ``False`` if a previous run elevated it

Env overrides: ``DEV_USER_EMAIL``, ``DEV_USER_PASSWORD``, ``DEV_USER_NAME``.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from sqlalchemy import select  # noqa: E402

# Register every ORM model with the SQLAlchemy registry before any query
# runs — Business has relationships that reference Location, Membership,
# etc., and the registry needs every class loaded to resolve those string
# references. Same import dance as app.main; intentionally not importing
# `app.main` itself because that builds the full FastAPI app at import time.
import app.modules.businesses.models  # noqa: E402, F401
import app.modules.email.models  # noqa: E402, F401
import app.modules.forecasting.models  # noqa: E402, F401
import app.modules.inventory.models  # noqa: E402, F401
import app.modules.items.models  # noqa: E402, F401
import app.modules.jobs.models  # noqa: E402, F401
import app.modules.locations.models  # noqa: E402, F401
import app.modules.members.models  # noqa: E402, F401
import app.modules.notifications.models  # noqa: E402, F401
import app.modules.ordering.models  # noqa: E402, F401
import app.modules.pos_integrations.models  # noqa: E402, F401
import app.modules.recipes.models  # noqa: E402, F401
import app.modules.suppliers.models  # noqa: E402, F401
import app.modules.users.models  # noqa: E402, F401
import app.modules.weather.models  # noqa: E402, F401
from app.database import get_session_factory  # noqa: E402
from app.modules.businesses.models import Business  # noqa: E402
from app.modules.users.models import Membership, User  # noqa: E402
from app.shared.security import hash_password  # noqa: E402

DEFAULT_EMAIL = os.environ.get("DEV_USER_EMAIL", "dev@example.com")
DEFAULT_PASSWORD = os.environ.get("DEV_USER_PASSWORD", "dev12345")
DEFAULT_NAME = os.environ.get("DEV_USER_NAME", "Development User")


def main() -> None:
    db = get_session_factory()()
    try:
        user = db.scalar(select(User).where(User.email == DEFAULT_EMAIL))
        if user is None:
            user = User(
                email=DEFAULT_EMAIL,
                hashed_password=hash_password(DEFAULT_PASSWORD),
                full_name=DEFAULT_NAME,
                is_active=True,
                is_superuser=False,
            )
            db.add(user)
            db.flush()
            print(f"Created user {DEFAULT_EMAIL!r} (id={user.id})")
        else:
            user.hashed_password = hash_password(DEFAULT_PASSWORD)
            user.is_active = True
            # Defensive: an earlier version of this script set the dev user
            # to superuser, which silently bypassed every membership check.
            # Always drop it back to a regular user.
            if user.is_superuser:
                user.is_superuser = False
                print("Downgraded dev user from superuser to regular user.")
            print(f"Updated existing user {DEFAULT_EMAIL!r} (id={user.id})")

        # ── Cleanup: revoke memberships on businesses owned by other users ──
        revoked = 0
        existing_memberships = list(
            db.scalars(
                select(Membership).where(
                    Membership.user_id == user.id,
                    Membership.is_active.is_(True),
                )
            ).all()
        )
        for mem in existing_memberships:
            other_member = db.scalar(
                select(Membership).where(
                    Membership.business_id == mem.business_id,
                    Membership.user_id != user.id,
                    Membership.is_active.is_(True),
                )
            )
            if other_member is not None:
                # A real user owns this business — the dev user's
                # membership is leftover from the previous bug. Drop it.
                db.delete(mem)
                revoked += 1
        if revoked:
            db.flush()
            print(
                f"Revoked {revoked} membership(s) on businesses owned by other users."
            )

        # ── Grant memberships on unowned (seed) businesses ──
        businesses = list(db.scalars(select(Business)).all())
        if not businesses:
            print("No businesses to grant memberships for — seed sample data first.")
        else:
            dev_membership_business_ids = {
                m.business_id
                for m in db.scalars(
                    select(Membership).where(
                        Membership.user_id == user.id,
                        Membership.is_active.is_(True),
                    )
                ).all()
            }
            added = 0
            for b in businesses:
                if b.id in dev_membership_business_ids:
                    continue
                # Only grab businesses with no existing active members —
                # that's the signature of a seeded test tenant. Anything
                # else belongs to a real user account.
                has_other_member = db.scalar(
                    select(Membership).where(
                        Membership.business_id == b.id,
                        Membership.is_active.is_(True),
                    )
                )
                if has_other_member is not None:
                    continue
                db.add(
                    Membership(
                        user_id=user.id,
                        business_id=b.id,
                        role="owner",
                        is_active=True,
                    )
                )
                added += 1
            if added:
                print(f"Granted owner membership on {added} unowned business(es).")
            else:
                print("No unowned businesses to grant memberships for.")

        db.commit()
        print(f"\nReady. Sign in with {DEFAULT_EMAIL} / {DEFAULT_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
