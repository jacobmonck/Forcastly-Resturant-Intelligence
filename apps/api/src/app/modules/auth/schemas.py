from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.modules.users.schemas import MembershipOut, UserOut


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)
    # Optional — if present, the new account is added to the invite's
    # business with the invite's role immediately. Lets a teammate hand
    # someone a single sign-up link instead of "sign up, then come back
    # and paste this code."
    invite_code: str | None = Field(default=None, min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """Returned by both ``/auth/login`` and ``/auth/register``.

    Includes the user + membership snapshot so the frontend doesn't need a
    second ``/me`` call to bootstrap the session.
    """

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut
    memberships: list[MembershipOut] = []
