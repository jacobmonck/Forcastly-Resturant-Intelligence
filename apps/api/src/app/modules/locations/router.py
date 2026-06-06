from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.locations.schemas import LocationCreate, LocationOut, LocationUpdate
from app.modules.locations.service import LocationService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(prefix="/businesses/{business_id}/locations", tags=["locations"])


@router.post("", response_model=LocationOut, status_code=201)
def create_location(
    business_id: uuid.UUID,
    payload: LocationCreate,
    db: Session = Depends(get_db),
) -> LocationOut:
    svc = LocationService(db)
    loc = svc.create(business_id, payload)
    db.commit()
    return LocationOut.model_validate(loc)


@router.get("", response_model=PaginatedResponse[LocationOut])
def list_locations(
    business_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LocationOut]:
    svc = LocationService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_by_business(business_id, offset=params.offset, limit=params.limit)
    return PaginatedResponse[LocationOut].create(
        items=[LocationOut.model_validate(loc) for loc in items],
        total=total,
        params=params,
    )


@router.get("/{location_id}", response_model=LocationOut)
def get_location(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> LocationOut:
    svc = LocationService(db)
    return LocationOut.model_validate(svc.get(location_id, business_id))


@router.patch("/{location_id}", response_model=LocationOut)
def update_location(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    payload: LocationUpdate,
    db: Session = Depends(get_db),
) -> LocationOut:
    svc = LocationService(db)
    loc = svc.update(location_id, business_id, payload)
    db.commit()
    return LocationOut.model_validate(loc)
