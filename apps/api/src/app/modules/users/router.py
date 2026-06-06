from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.users.schemas import MembershipOut, MeOut, UserOut
from app.modules.users.service import UserService

router = APIRouter(tags=["users"])


@router.get("/me", response_model=MeOut)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeOut:
    """Return the authenticated user plus their active business memberships.

    The frontend calls this once at app boot to populate the business
    switcher and to confirm the cached JWT is still valid. If the token
    is missing or expired the dependency raises 401 and the API client
    clears the local session.
    """
    memberships = UserService(db).list_memberships(current_user.id)
    return MeOut(
        user=UserOut.model_validate(current_user),
        memberships=[MembershipOut.model_validate(m) for m in memberships],
    )
