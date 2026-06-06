from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import UnauthorizedError
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.modules.auth.service import AuthError, AuthService
from app.modules.auth.tokens import create_access_token
from app.modules.users.schemas import MembershipOut, UserOut
from app.modules.users.service import UserService
from app.shared.rate_limit import client_ip, get_limiter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Create a new user account and immediately issue a session token.

    No email verification — the user is active on creation and can sign in
    right away. If ``invite_code`` is supplied, the new account joins the
    corresponding business with the invite's role in the same transaction
    (and fails the whole registration on a bad code, so the user is never
    half-created).
    """
    from app.modules.members.service import InviteService

    # 5 registrations per IP per hour. Stops mass-signup bots; legitimate
    # users will almost never bump this on a single network.
    get_limiter().enforce(
        "auth.register.ip",
        client_ip(request.client.host if request.client else None),
        limit=5,
        window_seconds=3600,
        message="Too many sign-up attempts from this network. Try again later.",
    )

    invite = None
    if payload.invite_code:
        # Validate the invite BEFORE creating the user so a bad code never
        # produces a half-created account. ``lookup_redeemable`` raises
        # NotFoundError / ValidationError, both of which surface as a
        # standard error envelope to the caller without writing anything.
        invite = InviteService(db).lookup_redeemable(payload.invite_code)

    svc = AuthService(db)
    user = svc.register(payload.email, payload.password, payload.full_name)
    db.flush()  # need user.id for the membership row below

    if invite is not None:
        InviteService(db).redeem(invite, user)

    db.commit()
    db.refresh(user)

    memberships = UserService(db).list_memberships(user.id)
    membership_snapshot = [MembershipOut.model_validate(m) for m in memberships]

    token, expires_at = create_access_token(user.id)
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
        memberships=membership_snapshot,
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify credentials and return a bearer token + membership snapshot."""
    # Two-axis rate limit to catch both broad and targeted brute force:
    #   * IP bucket — stops a single attacker spraying many emails.
    #   * Email bucket — stops a distributed attack against one account.
    # Limits are conservative for an internal tool; revisit once the user
    # base is large enough that legitimate "forgot password" traffic
    # could plausibly bump 10/5min from one IP.
    limiter = get_limiter()
    ip_key = client_ip(request.client.host if request.client else None)
    limiter.enforce(
        "auth.login.ip",
        ip_key,
        limit=10,
        window_seconds=300,
        message="Too many sign-in attempts from this network. Wait a few minutes.",
    )
    normalized_email = payload.email.strip().lower()
    limiter.enforce(
        "auth.login.email",
        normalized_email,
        limit=5,
        window_seconds=3600,
        message="Too many sign-in attempts for this account. Wait an hour or reset your password.",
    )

    svc = AuthService(db)
    try:
        user = svc.authenticate(payload.email, payload.password)
    except AuthError as exc:
        # 401 with a generic message — `authenticate()` deliberately blends
        # "unknown user" and "bad password" so we don't leak email existence.
        raise UnauthorizedError(str(exc)) from exc

    memberships = UserService(db).list_memberships(user.id)
    token, expires_at = create_access_token(user.id)
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
        memberships=[MembershipOut.model_validate(m) for m in memberships],
    )
