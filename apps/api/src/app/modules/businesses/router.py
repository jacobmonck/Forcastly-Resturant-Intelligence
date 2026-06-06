from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.exceptions import ForbiddenError
from app.modules.businesses.schemas import BusinessCreate, BusinessOut, BusinessUpdate
from app.modules.businesses.service import BusinessService
from app.modules.members import permissions
from app.modules.users.models import User
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(prefix="/businesses", tags=["businesses"])


@router.post("", response_model=BusinessOut, status_code=201)
def create_business(
    payload: BusinessCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BusinessOut:
    svc = BusinessService(db)
    business = svc.create(payload, owner_user_id=current_user.id)
    db.commit()
    return BusinessOut.model_validate(business)


@router.get("", response_model=PaginatedResponse[BusinessOut])
def list_businesses(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[BusinessOut]:
    svc = BusinessService(db)
    params = PaginationParams(page=page, page_size=page_size)
    # Superusers see every tenant; everyone else only sees businesses they
    # have an active membership for.
    if current_user.is_superuser:
        items, total = svc.list_all(offset=params.offset, limit=params.limit)
    else:
        items, total = svc.list_for_user(
            current_user.id, offset=params.offset, limit=params.limit
        )
    return PaginatedResponse[BusinessOut].create(
        items=[BusinessOut.model_validate(b) for b in items],
        total=total,
        params=params,
    )


@router.get("/{business_id}", response_model=BusinessOut)
def get_business(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> BusinessOut:
    svc = BusinessService(db)
    return BusinessOut.model_validate(svc.get(business_id))


@router.patch("/{business_id}", response_model=BusinessOut)
def update_business(
    business_id: uuid.UUID,
    payload: BusinessUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BusinessOut:
    """Edit business settings. Owner or admin only.

    Deactivating the business (``is_active=False``) is owner-only — it
    effectively takes the tenant offline and an admin with a grudge
    shouldn't be able to do that. Other field edits (name, timezone,
    email, phone, vertical) are open to admins as well.
    """
    acting = permissions.require_manage_team(business_id, current_user, db)
    if payload.is_active is False and acting.role != "owner":
        raise ForbiddenError("Only owners can deactivate a business.")
    svc = BusinessService(db)
    business = svc.update(business_id, payload)
    db.commit()
    return BusinessOut.model_validate(business)
