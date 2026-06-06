"""
Shared FastAPI dependencies.

`get_current_user` validates the bearer token and returns the user row.
`require_business_access` builds on it: when the request path has a
``{business_id}`` segment, it also verifies the user has an active
membership for that business (or is a superuser).

The router wiring in ``main.py`` attaches ``require_business_access`` as
a router-level dependency to every protected router so individual
endpoints don't need to remember to authenticate. Endpoints that need
the actual user object can still depend on ``get_current_user`` directly
— FastAPI caches dependency resolution within a request, so the JWT is
only decoded once.
"""

from __future__ import annotations

import uuid

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import ForbiddenError, UnauthorizedError
from app.modules.auth.tokens import TokenError, decode_token
from app.modules.users.models import Membership, User


def get_session(db: Session = Depends(get_db)) -> Session:
    return db


def get_current_user(
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
) -> User:
    """Resolve the current user from the ``Authorization: Bearer <jwt>`` header.

    Raises ``UnauthorizedError`` (HTTP 401) for any failure — missing header,
    malformed token, expired token, unknown subject, deactivated user. The
    handler in ``shared/responses.py`` converts that into the standard
    ``{ error: { code, message } }`` envelope the frontend expects.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("Missing or invalid Authorization header.")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise UnauthorizedError("Empty bearer token.")

    try:
        payload = decode_token(token)
    except TokenError as exc:
        raise UnauthorizedError("Invalid or expired session.") from exc

    subject = payload.get("sub")
    if not subject:
        raise UnauthorizedError("Token is missing a subject claim.")

    try:
        user_id = uuid.UUID(str(subject))
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Token subject is not a valid user id.") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Session no longer valid.")
    return user


def require_business_access(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate, then enforce membership when a business_id is in the path.

    Used as a router-level dependency. Endpoints with no ``{business_id}``
    parameter (e.g. ``/me``, ``POST /businesses``, ``GET /businesses``)
    simply require a valid session; endpoints with a ``{business_id}``
    parameter additionally require an active membership for that business.

    Superusers bypass the membership check.
    """
    business_id_raw = request.path_params.get("business_id")
    if business_id_raw is None or current_user.is_superuser:
        return current_user

    try:
        business_id = uuid.UUID(str(business_id_raw))
    except (TypeError, ValueError):
        # Malformed UUID — let the endpoint return its native 404 rather
        # than masking it with a 403.
        return current_user

    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == current_user.id,
            Membership.business_id == business_id,
            Membership.is_active.is_(True),
        )
    )
    if membership is None:
        raise ForbiddenError("You do not have access to this business.")
    return current_user
