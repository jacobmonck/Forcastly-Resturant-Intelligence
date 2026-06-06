from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions import NotFoundError
from app.modules.locations.models import Location
from app.modules.locations.repository import LocationRepository
from app.modules.locations.schemas import LocationCreate, LocationUpdate
from app.shared.timestamps import utcnow


class LocationService:
    def __init__(self, db: Session) -> None:
        self.repo = LocationRepository(db)

    def create(self, business_id: uuid.UUID, payload: LocationCreate) -> Location:
        location = Location(
            business_id=business_id,
            name=payload.name,
            external_ref=payload.external_ref,
            address_line1=payload.address_line1,
            address_line2=payload.address_line2,
            city=payload.city,
            state=payload.state,
            postal_code=payload.postal_code,
            country=payload.country,
            timezone=payload.timezone,
            latitude=payload.latitude,
            longitude=payload.longitude,
        )
        return self.repo.create(location)

    def get(self, location_id: uuid.UUID, business_id: uuid.UUID) -> Location:
        loc = self.repo.get_by_id(location_id, business_id)
        if not loc:
            raise NotFoundError(f"Location {location_id} not found.")
        return loc

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Location], int]:
        return self.repo.list_by_business(business_id, offset=offset, limit=limit)

    def update(
        self, location_id: uuid.UUID, business_id: uuid.UUID, payload: LocationUpdate
    ) -> Location:
        location = self.get(location_id, business_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(location, field, value)
        location.updated_at = utcnow()
        return self.repo.save(location)
