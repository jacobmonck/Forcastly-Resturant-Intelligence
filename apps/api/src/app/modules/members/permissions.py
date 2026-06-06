"""
Role-aware authorization helpers for the team module.

The router calls these instead of inlining role checks so the rules
(ranking, "owners can't be modified by admins", "at least one owner must
remain", etc.) live in one place. The functions raise the codebase's
standard ``ForbiddenError`` / ``ValidationError`` rather than HTTPException
so the responses go through the same envelope as every other error.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.modules.users.models import Membership, User

# Roles ranked from least to most privileged. Used both for "can this
# manager assign this role" and "can role X act on role Y" checks.
ROLE_RANK: dict[str, int] = {"member": 1, "admin": 2, "owner": 3}


def role_rank(role: str) -> int:
    """Numeric rank. Unknown role → 0 (less than every real role)."""
    return ROLE_RANK.get(role, 0)


def get_acting_membership(
    business_id: uuid.UUID, user: User, db: Session
) -> Membership:
    """The acting user's own membership row for the business.

    Returns it for downstream rank comparisons. Superusers don't need a
    membership — we synthesise an owner-equivalent so the same rule code
    applies to them without special-casing every call site.
    """
    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.business_id == business_id,
            Membership.is_active.is_(True),
        )
    )
    if membership is None:
        if user.is_superuser:
            synthetic = Membership(
                user_id=user.id,
                business_id=business_id,
                role="owner",
                is_active=True,
            )
            return synthetic
        raise ForbiddenError("You are not a member of this business.")
    return membership


def require_manage_team(
    business_id: uuid.UUID, user: User, db: Session
) -> Membership:
    """Caller must be at least an admin to read/modify the team."""
    acting = get_acting_membership(business_id, user, db)
    if role_rank(acting.role) < ROLE_RANK["admin"]:
        raise ForbiddenError("Only owners and admins can manage the team.")
    return acting


def assert_can_assign_role(acting_role: str, target_role: str) -> None:
    """An actor may only assign a role at or below their own rank.

    Members never reach this check (``require_manage_team`` blocks them);
    admins can assign ``admin`` or ``member`` but not ``owner``; owners
    can assign any of the three.
    """
    if target_role not in ROLE_RANK:
        raise ValidationError(f"Unknown role: {target_role!r}")
    if role_rank(target_role) > role_rank(acting_role):
        raise ForbiddenError(
            f"You cannot assign the {target_role!r} role from your current role."
        )


def assert_can_modify_target(acting: Membership, target: Membership) -> None:
    """Block actors from modifying members who outrank them.

    A user can always act on themselves (used for self-removal/self-leave).
    For acting on others: the actor must be **at least** the target's
    rank — peers can act on peers (owner→owner promotion churn, admin
    demoting another admin) but lower ranks cannot touch higher ones.
    The "last active owner remains" constraint is enforced separately
    via :func:`assert_business_has_remaining_owner`.
    """
    if acting.user_id == target.user_id:
        return
    if role_rank(acting.role) < role_rank(target.role):
        raise ForbiddenError(
            "You cannot modify a member with a higher role than your own."
        )


def assert_business_has_remaining_owner(
    business_id: uuid.UUID,
    db: Session,
    excluding_membership_id: uuid.UUID | None = None,
) -> None:
    """Block changes that would leave a business with zero active owners.

    ``excluding_membership_id`` is the row about to change — pass it when
    you're about to remove or demote that row, so the check is "would
    there still be at least one *other* owner afterwards?"
    """
    stmt = select(Membership).where(
        Membership.business_id == business_id,
        Membership.role == "owner",
        Membership.is_active.is_(True),
    )
    if excluding_membership_id is not None:
        stmt = stmt.where(Membership.id != excluding_membership_id)
    if db.scalar(stmt) is None:
        raise ValidationError(
            "A business must keep at least one active owner. Promote someone else first."
        )


def load_target_membership(
    business_id: uuid.UUID, membership_id: uuid.UUID, db: Session
) -> Membership:
    """Fetch a membership and make sure it belongs to the right business."""
    target = db.get(Membership, membership_id)
    if target is None or target.business_id != business_id:
        raise NotFoundError("Membership not found.")
    return target
