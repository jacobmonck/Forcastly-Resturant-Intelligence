"""
Business membership + invite service.

Encapsulates the read/write paths for both the team list and the
invite-token flow. The router is intentionally thin and defers all rule
checks to ``permissions.py`` + the validators in this module.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy import update as sql_update
from sqlalchemy.orm import Session

from app.exceptions import ConflictError, NotFoundError, ValidationError
from app.modules.members.models import BusinessInvite
from app.modules.users.models import Membership, User

VALID_ROLES = {"owner", "admin", "member"}


# ── Helpers ───────────────────────────────────────────────────────────────


def _hash_code(plaintext: str) -> str:
    """SHA-256 of the user-supplied invite code.

    SHA-256 (not bcrypt) because invite codes have ~190 bits of entropy from
    ``secrets.token_urlsafe(24)`` — they're not user-chosen passwords, so a
    slow KDF would add cost without meaningfully increasing security.
    """
    return hashlib.sha256(plaintext.strip().encode("utf-8")).hexdigest()


def _generate_plaintext_code() -> str:
    # 24 random bytes → 32 chars URL-safe base64. Plenty of entropy and
    # short enough to paste into a phone keyboard.
    return secrets.token_urlsafe(24)


def _normalize_role(role: str) -> str:
    role = (role or "").strip().lower()
    if role not in VALID_ROLES:
        raise ValidationError(f"Unknown role: {role!r}")
    return role


# ── Members ───────────────────────────────────────────────────────────────


class MemberService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_members(self, business_id: uuid.UUID) -> list[dict]:
        """Active memberships joined to user details, oldest first.

        Ordering by ``created_at`` ascending so the original founders sit at
        the top of the team list; lexicographic ordering on `role` is wrong
        (admin < member < owner alphabetically) and a CASE expression is
        more complexity than the team page needs today.
        """
        rows = self.db.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(
                Membership.business_id == business_id,
                Membership.is_active.is_(True),
            )
            .order_by(Membership.created_at.asc())
        ).all()
        return [
            {
                "membership_id": m.id,
                "user_id": u.id,
                "business_id": m.business_id,
                "email": u.email,
                "full_name": u.full_name,
                "role": m.role,
                "is_active": m.is_active,
                "created_at": m.created_at,
            }
            for m, u in rows
        ]

    def add_by_email(
        self, business_id: uuid.UUID, email: str, role: str
    ) -> tuple[Membership, User]:
        normalized_email = email.strip().lower()
        user = self.db.scalar(select(User).where(User.email == normalized_email))
        if user is None or not user.is_active:
            # Same message in both "no user" and "user deactivated" cases —
            # otherwise an admin could probe which emails correspond to
            # deactivated accounts.
            raise NotFoundError(
                "No user with that email yet. Ask them to sign up first, "
                "or send them an invite code."
            )

        existing = self.db.scalar(
            select(Membership).where(
                Membership.business_id == business_id,
                Membership.user_id == user.id,
            )
        )
        if existing is not None:
            if existing.is_active:
                raise ConflictError("That user is already a member.")
            # Re-activate a previously removed membership with the new role.
            existing.is_active = True
            existing.role = _normalize_role(role)
            self.db.flush()
            return existing, user

        membership = Membership(
            user_id=user.id,
            business_id=business_id,
            role=_normalize_role(role),
            is_active=True,
        )
        self.db.add(membership)
        self.db.flush()
        return membership, user

    def update(
        self,
        membership: Membership,
        *,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> Membership:
        if role is not None:
            membership.role = _normalize_role(role)
        if is_active is not None:
            membership.is_active = bool(is_active)
        self.db.flush()
        return membership

    def remove(self, membership: Membership) -> None:
        # Soft-delete: keep the row so audit history isn't lost, but flip
        # is_active so the user immediately loses access on the next
        # `require_business_access` check.
        membership.is_active = False
        self.db.flush()


# ── Invites ───────────────────────────────────────────────────────────────


class InviteService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_business(self, business_id: uuid.UUID) -> list[BusinessInvite]:
        return list(
            self.db.scalars(
                select(BusinessInvite)
                .where(BusinessInvite.business_id == business_id)
                .order_by(BusinessInvite.created_at.desc())
            ).all()
        )

    def create(
        self,
        business_id: uuid.UUID,
        created_by_user_id: uuid.UUID,
        role: str,
        expires_in_days: int,
        max_uses: int,
    ) -> tuple[BusinessInvite, str]:
        plaintext = _generate_plaintext_code()
        invite = BusinessInvite(
            business_id=business_id,
            code_hash=_hash_code(plaintext),
            role=_normalize_role(role),
            created_by_user_id=created_by_user_id,
            expires_at=datetime.now(UTC) + timedelta(days=expires_in_days),
            max_uses=max_uses,
            uses_count=0,
            is_revoked=False,
        )
        self.db.add(invite)
        self.db.flush()
        return invite, plaintext

    def revoke(self, invite: BusinessInvite) -> None:
        invite.is_revoked = True
        self.db.flush()

    def get_for_business(
        self, business_id: uuid.UUID, invite_id: uuid.UUID
    ) -> BusinessInvite:
        invite = self.db.get(BusinessInvite, invite_id)
        if invite is None or invite.business_id != business_id:
            raise NotFoundError("Invite not found.")
        return invite

    def lookup_redeemable(self, plaintext_code: str) -> BusinessInvite:
        """Find an invite by code and verify it's still usable.

        Raises ``NotFoundError`` for unknown codes and ``ValidationError`` for
        codes that exist but are expired, revoked, or exhausted — same shape
        the redeem endpoint surfaces back to the user. The errors are
        distinguished so the UI can show "invalid code" vs "expired" with
        the right tone.
        """
        invite = self.db.scalar(
            select(BusinessInvite).where(
                BusinessInvite.code_hash == _hash_code(plaintext_code)
            )
        )
        if invite is None:
            raise NotFoundError("That invite code doesn't exist.")
        if invite.is_revoked:
            raise ValidationError("This invite has been revoked.")
        if invite.uses_count >= invite.max_uses:
            raise ValidationError("This invite has no remaining uses.")
        # SQLite drops tzinfo on read even with ``DateTime(timezone=True)``;
        # Postgres preserves it. Normalize to UTC-aware so the comparison
        # works regardless of backend.
        expires = invite.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires < datetime.now(UTC):
            raise ValidationError("This invite has expired.")
        return invite

    def redeem(self, invite: BusinessInvite, user: User) -> Membership:
        """Convert a usable invite into an active Membership for the user.

        Atomic-claim flow (closes the TOCTOU race where two concurrent
        redemptions both pass :py:meth:`lookup_redeemable`):

        1. ``UPDATE ... SET uses_count = uses_count + 1
           WHERE id = ? AND uses_count < max_uses AND is_revoked = false``
           — the rowcount is 1 only if a slot was actually available.
        2. If the rowcount was 0 someone else just consumed the last slot;
           raise ``ValidationError``.
        3. Then create/reactivate the membership row in the same
           transaction so a failure here rolls the slot increment back.
        """
        claim = self.db.execute(
            sql_update(BusinessInvite)
            .where(
                BusinessInvite.id == invite.id,
                BusinessInvite.uses_count < BusinessInvite.max_uses,
                BusinessInvite.is_revoked.is_(False),
            )
            .values(uses_count=BusinessInvite.uses_count + 1)
        )
        if claim.rowcount == 0:
            raise ValidationError("This invite was just used by someone else.")
        # Refresh so the in-memory `invite.uses_count` reflects the increment.
        self.db.refresh(invite)

        existing = self.db.scalar(
            select(Membership).where(
                Membership.business_id == invite.business_id,
                Membership.user_id == user.id,
            )
        )
        if existing is None:
            membership = Membership(
                user_id=user.id,
                business_id=invite.business_id,
                role=invite.role,
                is_active=True,
            )
            self.db.add(membership)
        elif not existing.is_active:
            existing.is_active = True
            existing.role = invite.role
            membership = existing
        else:
            # Idempotent re-redeem — don't change role on an already-active
            # member because that would let a stale "admin" invite quietly
            # demote an owner.
            membership = existing

        self.db.flush()
        return membership
