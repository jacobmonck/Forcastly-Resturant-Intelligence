from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions import NotFoundError
from app.modules.items.models import Item, ItemLocation
from app.modules.items.repository import ItemRepository
from app.modules.items.schemas import ItemCreate, ItemUpdate
from app.shared.timestamps import utcnow


class ItemService:
    def __init__(self, db: Session) -> None:
        self.repo = ItemRepository(db)

    def create(self, business_id: uuid.UUID, payload: ItemCreate) -> Item:
        item = Item(
            business_id=business_id,
            name=payload.name,
            sku=payload.sku,
            external_ref=payload.external_ref,
            category=payload.category,
            unit=payload.unit,
            price=payload.price,
            is_forecastable=payload.is_forecastable,
        )
        item = self.repo.create(item)

        if payload.location_ids:
            for loc_id in payload.location_ids:
                existing = self.repo.get_item_location(item.id, loc_id)
                if not existing:
                    il = ItemLocation(
                        item_id=item.id,
                        location_id=loc_id,
                        business_id=business_id,
                    )
                    self.repo.create_item_location(il)

        return item

    def get(self, item_id: uuid.UUID, business_id: uuid.UUID) -> Item:
        item = self.repo.get_by_id(item_id, business_id)
        if not item:
            raise NotFoundError(f"Item {item_id} not found.")
        return item

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Item], int]:
        return self.repo.list_by_business(business_id, offset=offset, limit=limit)

    def update(self, item_id: uuid.UUID, business_id: uuid.UUID, payload: ItemUpdate) -> Item:
        item = self.get(item_id, business_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(item, field, value)
        item.updated_at = utcnow()
        return self.repo.save(item)
