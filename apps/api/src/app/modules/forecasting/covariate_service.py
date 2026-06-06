from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.forecasting.repository import CovariateRepository
from app.modules.forecasting.schemas import CovariateBulkUpsertRequest, CovariateBulkUpsertResponse
from app.shared.timestamps import utcnow


class CovariateService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CovariateRepository(db)

    def bulk_upsert(
        self,
        business_id: uuid.UUID,
        payload: CovariateBulkUpsertRequest,
    ) -> CovariateBulkUpsertResponse:
        now = utcnow()
        rows = [
            {
                "business_id": business_id,
                "location_id": obs.location_id,
                "date": obs.date,
                "kind": obs.kind,
                "float_value": obs.float_value,
                "int_value": obs.int_value,
                "bool_value": obs.bool_value,
                "source": obs.source,
                "created_at": now,
                "updated_at": now,
            }
            for obs in payload.observations
        ]
        created, updated = self.repo.upsert_batch(rows)
        return CovariateBulkUpsertResponse(created=created, updated=updated)
