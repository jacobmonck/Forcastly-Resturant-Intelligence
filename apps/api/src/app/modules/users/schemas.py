from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr


class MembershipOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    role: str
    is_active: bool


class UserOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    is_superuser: bool
    created_at: datetime


class MeOut(BaseModel):
    user: UserOut
    memberships: list[MembershipOut] = []
