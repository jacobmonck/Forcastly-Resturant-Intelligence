from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass
class POSLocation:
    external_id: str
    name: str
    address: str | None = None


@dataclass
class POSItem:
    external_id: str
    name: str
    sku: str | None = None
    price: float | None = None


@dataclass
class POSOrderLine:
    item_external_id: str
    item_name: str
    quantity: float
    unit_price: float | None = None
    total: float | None = None


@dataclass
class POSOrder:
    external_id: str
    location_external_id: str
    order_date: date
    lines: list[POSOrderLine]
    raw_payload: dict[str, Any]


class POSProvider(ABC):
    @abstractmethod
    def sync_locations(self) -> list[POSLocation]: ...

    @abstractmethod
    def sync_items(self) -> list[POSItem]: ...

    @abstractmethod
    def sync_orders(
        self, location_external_id: str, start_date: date, end_date: date
    ) -> list[POSOrder]: ...

    @abstractmethod
    def handle_webhook(self, payload: dict[str, Any]) -> None: ...
