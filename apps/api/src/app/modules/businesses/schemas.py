from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class BusinessCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    email: EmailStr | None = None
    phone: str | None = None
    timezone: str = "UTC"
    # Cold-start signal for forecast engine selection — see
    # engine_selector.VERTICAL_DEFAULTS for values with built-in defaults.
    vertical: str | None = Field(default=None, max_length=50)


class BusinessUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = None
    timezone: str | None = None
    vertical: str | None = Field(default=None, max_length=50)
    is_active: bool | None = None


class BusinessOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    slug: str
    email: str | None
    phone: str | None
    timezone: str
    vertical: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
