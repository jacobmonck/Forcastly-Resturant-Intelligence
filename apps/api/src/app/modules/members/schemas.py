from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Role = Literal["owner", "admin", "member"]


class MemberOut(BaseModel):
    """One row of the team page — a User joined to their Membership row."""

    model_config = {"from_attributes": True}

    membership_id: uuid.UUID
    user_id: uuid.UUID
    business_id: uuid.UUID
    email: EmailStr
    full_name: str | None
    role: Role
    is_active: bool
    created_at: datetime


class AddMemberByEmail(BaseModel):
    """``POST /businesses/{id}/members`` — direct add by existing-user email."""

    email: EmailStr
    role: Role = "member"


class UpdateMember(BaseModel):
    """``PATCH /businesses/{id}/members/{membership_id}``.

    Either field may be omitted (model_dump(exclude_unset=True)) so callers
    can change just the role or just deactivate.
    """

    role: Role | None = None
    is_active: bool | None = None


# ── Invite codes ───────────────────────────────────────────────────────────


class CreateInvite(BaseModel):
    role: Role = "member"
    expires_in_days: int = Field(default=7, ge=1, le=90)
    max_uses: int = Field(default=1, ge=1, le=1000)


class InviteOut(BaseModel):
    """List/get view of an invite. **Does not** include the plaintext code —
    that is returned exactly once, by ``CreateInviteResponse``."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    role: Role
    created_by_user_id: uuid.UUID
    expires_at: datetime
    max_uses: int
    uses_count: int
    is_revoked: bool
    created_at: datetime


class CreateInviteResponse(InviteOut):
    """Returned only by ``POST /businesses/{id}/invites``.

    The ``code`` field is the plaintext token and is never persisted; if the
    creator loses it they must generate a new invite.
    """

    code: str


class RedeemInviteRequest(BaseModel):
    code: str = Field(..., min_length=8, max_length=128)


class InvitePreview(BaseModel):
    """Public-shaped preview returned by ``GET /invites/{code}/preview`` so
    a signed-in user can see what they're about to join before clicking
    accept."""

    business_id: uuid.UUID
    business_name: str
    role: Role
    expires_at: datetime
