"""Public waitlist endpoint.

Mounted *outside* the `protected` dependency block in main.py — like the
auth router — so unauthenticated visitors on the marketing page can
submit. Anti-enumeration: always returns ``{"status": "joined"}`` on
valid input (new email, duplicate, OR honeypot all look identical to
the client). 422 only for malformed bodies. 429 for rate-limited IPs.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.waitlist.schemas import WaitlistCreateIn, WaitlistCreateOut
from app.modules.waitlist.service import WaitlistService
from app.shared.rate_limit import client_ip, get_limiter

router = APIRouter(tags=["waitlist"])


@router.post("/waitlist", response_model=WaitlistCreateOut)
def join_waitlist(
    payload: WaitlistCreateIn,
    request: Request,
    db: Session = Depends(get_db),
) -> WaitlistCreateOut:
    """Capture an email into the waitlist.

    Response is intentionally identical for new + duplicate + honeypot
    submissions so this endpoint can't be used as a "is X on the list"
    oracle.
    """

    ip = request.client.host if request.client else None

    # 5 submissions per IP per hour. The database does the actual
    # de-duplication, but capping the rate makes scripted enumeration
    # slow even if the attacker is rotating only email, not IP.
    get_limiter().enforce(
        "waitlist.join.ip",
        client_ip(ip),
        limit=5,
        window_seconds=3600,
    )

    # Read attribution data from the server-trusted side. The client
    # cannot smuggle these in the body — Pydantic only sees `email`,
    # `source`, `company_phone` from the schema; anything else is
    # silently dropped by Pydantic's BaseModel.
    referrer = (
        request.headers.get("referer")
        or request.headers.get("referrer")
        or None
    )
    user_agent = request.headers.get("user-agent") or None

    # Race-handle: WaitlistService.join is SELECT-then-INSERT; two
    # concurrent requests with the same new email can both pass the
    # existence check, then the second's flush will raise IntegrityError
    # from the unique constraint on `waitlist_entries.email`. We wrap
    # the service call + flush in a SAVEPOINT so that only the racing
    # insert is rolled back; the outer commit finalises on the happy
    # path. The client always gets 200 so this endpoint can't be used
    # as a "is X on the list" oracle.
    try:
        with db.begin_nested():
            WaitlistService(db).join(
                email=payload.email,
                source=payload.source,
                referrer=referrer,
                user_agent=user_agent,
                ip_address=ip,
                honeypot=payload.company_phone,
            )
        db.commit()
    except IntegrityError:
        # begin_nested already rolled back the savepoint on exit.
        # A bare rollback here would discard *all* prior session work so
        # we skip it — the savepoint rollback is sufficient to leave the
        # session clean for the connection pool.
        pass

    return WaitlistCreateOut(status="joined")
