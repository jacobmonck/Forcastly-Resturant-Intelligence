"""
Registration + password authentication.

This is the only place the codebase touches `hashed_password` directly —
every other access point should go through these helpers so the hashing
algorithm can be swapped centrally.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import ConflictError, ValidationError
from app.modules.users.models import User
from app.shared.security import hash_password, verify_password


class AuthError(Exception):
    """Raised for any login failure. The router maps this to 401 — we
    deliberately do not distinguish "no such user" from "wrong password"
    in error messages to avoid leaking which emails are registered."""


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def register(self, email: str, password: str, full_name: str | None = None) -> User:
        normalized = email.strip().lower()
        if not normalized:
            raise ValidationError("Email is required.")

        existing = self.db.scalar(select(User).where(User.email == normalized))
        if existing is not None:
            # Deliberately vague so an attacker can't enumerate which emails
            # are registered just by probing /auth/register. Real users who
            # already have an account will see this on second sign-up and
            # try sign-in instead.
            raise ConflictError(
                "Unable to create an account with the supplied details. "
                "If you already have an account, sign in instead."
            )

        user = User(
            email=normalized,
            hashed_password=hash_password(password),
            full_name=(full_name or "").strip() or None,
            is_active=True,
            is_superuser=False,
        )
        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)
        return user

    def authenticate(self, email: str, password: str) -> User:
        normalized = email.strip().lower()
        user = self.db.scalar(select(User).where(User.email == normalized))
        if user is None or not user.is_active:
            raise AuthError("Invalid email or password.")
        if not verify_password(password, user.hashed_password):
            raise AuthError("Invalid email or password.")
        return user
