from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.exceptions import NotFoundError
from app.modules.members import permissions
from app.modules.members.schemas import (
    AddMemberByEmail,
    CreateInvite,
    CreateInviteResponse,
    InviteOut,
    InvitePreview,
    MemberOut,
    RedeemInviteRequest,
    UpdateMember,
)
from app.modules.members.service import InviteService, MemberService
from app.modules.users.models import User
from app.modules.users.schemas import MembershipOut
from app.shared.rate_limit import client_ip, get_limiter

router = APIRouter(tags=["members"])


# ── Members under /businesses/{business_id}/members ──────────────────────────


@router.get(
    "/businesses/{business_id}/members",
    response_model=list[MemberOut],
)
def list_members(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MemberOut]:
    """Active members + their user details.

    Every member can see the roster — limiting visibility to admins/owners
    would surprise users who legitimately want to know who they're
    collaborating with.
    """
    permissions.get_acting_membership(business_id, current_user, db)
    return [MemberOut(**row) for row in MemberService(db).list_members(business_id)]


@router.post(
    "/businesses/{business_id}/members",
    response_model=MemberOut,
    status_code=201,
)
def add_member(
    business_id: uuid.UUID,
    payload: AddMemberByEmail,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MemberOut:
    """Add an existing user to the business by email. Owner/admin only."""
    acting = permissions.require_manage_team(business_id, current_user, db)
    permissions.assert_can_assign_role(acting.role, payload.role)

    # If a previously-removed membership exists for this email, re-activating
    # it must respect the rank rules — otherwise an admin could "re-add" a
    # former owner as a member and effectively demote them. We look up the
    # existing row here so the service stays free of permission concerns.
    from sqlalchemy import select

    from app.modules.users.models import Membership as _Membership
    from app.modules.users.models import User as _User

    existing = db.scalar(
        select(_Membership)
        .join(_User, _User.id == _Membership.user_id)
        .where(
            _User.email == payload.email.strip().lower(),
            _Membership.business_id == business_id,
        )
    )
    if existing is not None:
        permissions.assert_can_modify_target(acting, existing)

    membership, user = MemberService(db).add_by_email(
        business_id, payload.email, payload.role
    )
    db.commit()
    return MemberOut(
        membership_id=membership.id,
        user_id=user.id,
        business_id=membership.business_id,
        email=user.email,
        full_name=user.full_name,
        role=membership.role,
        is_active=membership.is_active,
        created_at=membership.created_at,
    )


@router.patch(
    "/businesses/{business_id}/members/{membership_id}",
    response_model=MemberOut,
)
def update_member(
    business_id: uuid.UUID,
    membership_id: uuid.UUID,
    payload: UpdateMember,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MemberOut:
    """Change a member's role or activation state. Owner/admin only.

    Admins cannot modify owners, and the last owner cannot be demoted or
    deactivated — promote someone else first.
    """
    acting = permissions.require_manage_team(business_id, current_user, db)
    target = permissions.load_target_membership(business_id, membership_id, db)
    permissions.assert_can_modify_target(acting, target)

    data = payload.model_dump(exclude_unset=True)
    new_role = data.get("role")
    new_active = data.get("is_active")

    if new_role is not None:
        permissions.assert_can_assign_role(acting.role, new_role)
        # Demoting the last remaining owner is what the constraint check guards.
        if target.role == "owner" and new_role != "owner":
            permissions.assert_business_has_remaining_owner(
                business_id, db, excluding_membership_id=target.id
            )
    if new_active is False and target.role == "owner":
        permissions.assert_business_has_remaining_owner(
            business_id, db, excluding_membership_id=target.id
        )

    updated = MemberService(db).update(target, role=new_role, is_active=new_active)
    db.commit()
    user = db.get(User, updated.user_id)
    if user is None:
        # Should be unreachable — FK guarantees the user exists — but if
        # cascade ordering ever changes we'd rather 404 than 500.
        raise NotFoundError("Member user no longer exists.")
    return MemberOut(
        membership_id=updated.id,
        user_id=user.id,
        business_id=updated.business_id,
        email=user.email,
        full_name=user.full_name,
        role=updated.role,
        is_active=updated.is_active,
        created_at=updated.created_at,
    )


@router.delete(
    "/businesses/{business_id}/members/{membership_id}",
    status_code=204,
)
def remove_member(
    business_id: uuid.UUID,
    membership_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Remove a member (soft-deactivate).

    Either the acting user themselves (self-leave) or an admin/owner acting
    on someone of lower rank may call this. The last active owner cannot
    be removed; the membership stays in the database with ``is_active=False``
    so audit history isn't lost.
    """
    target = permissions.load_target_membership(business_id, membership_id, db)
    if target.user_id == current_user.id:
        # Self-leave path — bypasses the manage-team check.
        if target.role == "owner":
            permissions.assert_business_has_remaining_owner(
                business_id, db, excluding_membership_id=target.id
            )
    else:
        acting = permissions.require_manage_team(business_id, current_user, db)
        permissions.assert_can_modify_target(acting, target)
        if target.role == "owner":
            permissions.assert_business_has_remaining_owner(
                business_id, db, excluding_membership_id=target.id
            )

    MemberService(db).remove(target)
    db.commit()


# ── Invites under /businesses/{business_id}/invites ──────────────────────────


@router.get(
    "/businesses/{business_id}/invites",
    response_model=list[InviteOut],
)
def list_invites(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InviteOut]:
    permissions.require_manage_team(business_id, current_user, db)
    invites = InviteService(db).list_for_business(business_id)
    return [InviteOut.model_validate(i) for i in invites]


@router.post(
    "/businesses/{business_id}/invites",
    response_model=CreateInviteResponse,
    status_code=201,
)
def create_invite(
    business_id: uuid.UUID,
    payload: CreateInvite,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CreateInviteResponse:
    """Mint a new invite code. **Plaintext is in the response — never
    persisted.** If the caller closes the dialog before copying, they need
    to create a new invite."""
    acting = permissions.require_manage_team(business_id, current_user, db)
    permissions.assert_can_assign_role(acting.role, payload.role)

    invite, plaintext = InviteService(db).create(
        business_id=business_id,
        created_by_user_id=current_user.id,
        role=payload.role,
        expires_in_days=payload.expires_in_days,
        max_uses=payload.max_uses,
    )
    db.commit()
    return CreateInviteResponse(
        id=invite.id,
        business_id=invite.business_id,
        role=invite.role,
        created_by_user_id=invite.created_by_user_id,
        expires_at=invite.expires_at,
        max_uses=invite.max_uses,
        uses_count=invite.uses_count,
        is_revoked=invite.is_revoked,
        created_at=invite.created_at,
        code=plaintext,
    )


@router.delete(
    "/businesses/{business_id}/invites/{invite_id}",
    status_code=204,
)
def revoke_invite(
    business_id: uuid.UUID,
    invite_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    permissions.require_manage_team(business_id, current_user, db)
    svc = InviteService(db)
    invite = svc.get_for_business(business_id, invite_id)
    svc.revoke(invite)
    db.commit()


# ── Invite redemption (any authenticated user) ───────────────────────────────


@router.post("/invites/preview", response_model=InvitePreview)
def preview_invite(
    payload: RedeemInviteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvitePreview:
    """Show what a code unlocks before the user commits to redeeming it."""
    from app.modules.businesses.models import Business

    invite = InviteService(db).lookup_redeemable(payload.code)
    business = db.get(Business, invite.business_id)
    if business is None:
        # Cascade-delete would normally clean these up, but guard anyway.
        raise NotFoundError("This invite points at a business that no longer exists.")
    # current_user not used directly — its only role is to ensure the
    # caller is authenticated (the router-level dependency does this).
    _ = current_user
    return InvitePreview(
        business_id=business.id,
        business_name=business.name,
        role=invite.role,
        expires_at=invite.expires_at,
    )


@router.post(
    "/invites/redeem",
    response_model=MembershipOut,
    status_code=201,
)
def redeem_invite(
    payload: RedeemInviteRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MembershipOut:
    # 30 redemption attempts per IP per minute. Invite codes have ~190 bits
    # of entropy so guessing is infeasible regardless, but capping the rate
    # prevents bot traffic from running up DB queries.
    get_limiter().enforce(
        "invite.redeem.ip",
        client_ip(request.client.host if request.client else None),
        limit=30,
        window_seconds=60,
    )
    svc = InviteService(db)
    invite = svc.lookup_redeemable(payload.code)
    membership = svc.redeem(invite, current_user)
    db.commit()
    return MembershipOut.model_validate(membership)
