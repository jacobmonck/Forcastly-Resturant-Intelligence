from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.config import get_settings
from app.exceptions import ValidationError
from app.modules.forecasting.repository import SalesObservationRepository
from app.modules.forecasting.schemas import (
    SalesBulkUpsertRequest,
    SalesBulkUpsertResponse,
    SalesObservationIn,
)
from app.modules.items.repository import ItemRepository
from app.modules.locations.repository import LocationRepository
from app.shared.timestamps import utcnow


class SalesService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SalesObservationRepository(db)
        self.item_repo = ItemRepository(db)
        self.loc_repo = LocationRepository(db)
        self.settings = get_settings()

    def bulk_upsert(
        self,
        business_id: uuid.UUID,
        payload: SalesBulkUpsertRequest,
    ) -> SalesBulkUpsertResponse:
        if len(payload.observations) > self.settings.max_bulk_observations_per_request:
            raise ValidationError(
                f"Exceeded maximum of {self.settings.max_bulk_observations_per_request} "
                "observations per request."
            )

        rows: list[dict] = []
        errors: list[str] = []
        now = utcnow()

        for obs in payload.observations:
            try:
                location_id = self._resolve_location(obs, business_id)
                item_id = self._resolve_item(obs, business_id)

                rows.append(
                    {
                        "business_id": business_id,
                        "location_id": location_id,
                        "item_id": item_id,
                        "date": obs.date,
                        "units_sold": obs.units_sold,
                        "revenue": obs.revenue,
                        "source": obs.source,
                        "created_at": now,
                        "updated_at": now,
                    }
                )
            except Exception as e:
                errors.append(str(e))

        created, updated = self.repo.upsert_batch(rows)
        return SalesBulkUpsertResponse(created=created, updated=updated, errors=errors)

    def _resolve_location(self, obs: SalesObservationIn, business_id: uuid.UUID) -> uuid.UUID:
        if obs.location_id:
            loc = self.loc_repo.get_by_id(obs.location_id, business_id)
            if not loc:
                raise ValueError(f"Location {obs.location_id} not found.")
            return loc.id

        if obs.location_external_ref:
            from sqlalchemy import select

            from app.modules.locations.models import Location

            stmt = select(Location).where(
                Location.business_id == business_id,
                Location.external_ref == obs.location_external_ref,
            )
            loc = self.db.scalar(stmt)
            if not loc:
                raise ValueError(
                    f"Location with external_ref '{obs.location_external_ref}' not found."
                )
            return loc.id

        raise ValueError("Either location_id or location_external_ref is required.")

    def _resolve_item(self, obs: SalesObservationIn, business_id: uuid.UUID) -> uuid.UUID:
        if obs.item_id:
            item = self.item_repo.get_by_id(obs.item_id, business_id)
            if not item:
                raise ValueError(f"Item {obs.item_id} not found.")
            return item.id

        if obs.item_external_ref:
            item = self.item_repo.get_by_external_ref(obs.item_external_ref, business_id)
            if not item:
                raise ValueError(f"Item with external_ref '{obs.item_external_ref}' not found.")
            return item.id

        raise ValueError("Either item_id or item_external_ref is required.")
