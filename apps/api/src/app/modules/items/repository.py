from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.items.models import Item, ItemLocation


class ItemRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, item_id: uuid.UUID, business_id: uuid.UUID) -> Item | None:
        stmt = select(Item).where(Item.id == item_id, Item.business_id == business_id)
        return self.db.scalar(stmt)

    def get_by_external_ref(self, external_ref: str, business_id: uuid.UUID) -> Item | None:
        stmt = select(Item).where(
            Item.external_ref == external_ref, Item.business_id == business_id
        )
        return self.db.scalar(stmt)

    def get_by_ids(self, item_ids: list[uuid.UUID], business_id: uuid.UUID) -> list[Item]:
        stmt = select(Item).where(Item.id.in_(item_ids), Item.business_id == business_id)
        return list(self.db.scalars(stmt).all())

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Item], int]:
        count = (
            self.db.scalar(
                select(func.count()).select_from(Item).where(Item.business_id == business_id)
            )
            or 0
        )
        stmt = (
            select(Item)
            .where(Item.business_id == business_id)
            .order_by(Item.name)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), count

    def create(self, item: Item) -> Item:
        self.db.add(item)
        self.db.flush()
        self.db.refresh(item)
        return item

    def save(self, item: Item) -> Item:
        self.db.flush()
        self.db.refresh(item)
        return item

    def create_item_location(self, il: ItemLocation) -> ItemLocation:
        self.db.add(il)
        self.db.flush()
        return il

    def get_item_location(self, item_id: uuid.UUID, location_id: uuid.UUID) -> ItemLocation | None:
        stmt = select(ItemLocation).where(
            ItemLocation.item_id == item_id,
            ItemLocation.location_id == location_id,
        )
        return self.db.scalar(stmt)

    def list_forecastable_series(
        self,
        business_id: uuid.UUID,
        location_ids: list[uuid.UUID] | None = None,
        item_ids: list[uuid.UUID] | None = None,
    ) -> list[ItemLocation]:
        stmt = (
            select(ItemLocation)
            .join(Item, Item.id == ItemLocation.item_id)
            .where(
                ItemLocation.business_id == business_id,
                ItemLocation.is_active.is_(True),
                Item.is_active.is_(True),
                Item.is_forecastable.is_(True),
            )
        )
        if location_ids:
            stmt = stmt.where(ItemLocation.location_id.in_(location_ids))
        if item_ids:
            stmt = stmt.where(ItemLocation.item_id.in_(item_ids))
        return list(self.db.scalars(stmt).all())
