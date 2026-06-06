"""
JWT issuance and validation.

Single signing key from `settings.secret_key`. Algorithm fixed at HS256 —
asymmetric (RS256/ES256) is overkill for a single-process deployment and
adds key-management cost the current footprint doesn't justify.

Tokens carry only `sub` (user UUID as string), `iat`, and `exp`. We do
*not* embed memberships in the token — they change too often, and putting
authorization state in the JWT means a revoked membership keeps working
until the token expires. Instead, every protected endpoint re-checks
membership against the database via `require_business_access`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt

from app.config import get_settings

ALGORITHM = "HS256"
# 7 days — internal tool, no refresh tokens. Re-evaluate when adding teams.
ACCESS_TOKEN_TTL = timedelta(days=7)


class TokenError(Exception):
    """Raised when a JWT cannot be decoded or has expired."""


def create_access_token(user_id: uuid.UUID, ttl: timedelta | None = None) -> tuple[str, datetime]:
    """Return ``(token, expires_at)`` for a given user.

    `expires_at` is returned alongside the token so the frontend can show a
    correct "session expires at" hint without re-decoding the JWT.
    """
    now = datetime.now(UTC)
    expires_at = now + (ttl or ACCESS_TOKEN_TTL)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, get_settings().secret_key, algorithm=ALGORITHM)
    return token, expires_at


def decode_token(token: str) -> dict[str, Any]:
    """Decode + validate a JWT. Raises ``TokenError`` on any failure."""
    try:
        return jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise TokenError(str(exc)) from exc
