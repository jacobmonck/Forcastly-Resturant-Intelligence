from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

import httpx

from app.exceptions import ExternalServiceError
from app.modules.pos_integrations.providers.base import (
    POSItem,
    POSLocation,
    POSOrder,
    POSOrderLine,
    POSProvider,
)

logger = logging.getLogger(__name__)

SQUARE_SANDBOX_URL = "https://connect.squareupsandbox.com"
SQUARE_PRODUCTION_URL = "https://connect.squareup.com"


class SquarePOSProvider(POSProvider):
    def __init__(self, access_token: str, environment: str = "sandbox") -> None:
        self._token = access_token
        self._base_url = SQUARE_SANDBOX_URL if environment == "sandbox" else SQUARE_PRODUCTION_URL
        self._headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Square-Version": "2024-01-18",
        }

    def _get(self, path: str, params: dict | None = None) -> dict:
        url = self._base_url + path
        try:
            with httpx.Client(timeout=30) as client:
                resp = client.get(url, headers=self._headers, params=params or {})
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            raise ExternalServiceError(
                f"Square API error {e.response.status_code} at {path}: {e.response.text[:200]}"
            ) from e
        except httpx.RequestError as e:
            raise ExternalServiceError(f"Square request error: {e}") from e

    def _post(self, path: str, body: dict) -> dict:
        url = self._base_url + path
        try:
            with httpx.Client(timeout=30) as client:
                resp = client.post(url, headers=self._headers, json=body)
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            raise ExternalServiceError(
                f"Square API error {e.response.status_code} at {path}: {e.response.text[:200]}"
            ) from e
        except httpx.RequestError as e:
            raise ExternalServiceError(f"Square request error: {e}") from e

    def sync_locations(self) -> list[POSLocation]:
        data = self._get("/v2/locations")
        locations = []
        for loc in data.get("locations", []):
            address_parts = []
            addr = loc.get("address", {})
            if addr.get("address_line_1"):
                address_parts.append(addr["address_line_1"])
            if addr.get("locality"):
                address_parts.append(addr["locality"])
            locations.append(
                POSLocation(
                    external_id=loc["id"],
                    name=loc.get("name", "Unknown"),
                    address=", ".join(address_parts) or None,
                )
            )
        return locations

    def sync_items(self) -> list[POSItem]:
        data = self._get("/v2/catalog/list", params={"types": "ITEM"})
        items = []
        for obj in data.get("objects", []):
            if obj.get("type") != "ITEM":
                continue
            item_data = obj.get("item_data", {})
            variations = item_data.get("variations", [])
            price = None
            if variations:
                var = variations[0].get("item_variation_data", {})
                price_money = var.get("price_money", {})
                if price_money.get("amount"):
                    price = price_money["amount"] / 100.0

            items.append(
                POSItem(
                    external_id=obj["id"],
                    name=item_data.get("name", "Unknown"),
                    price=price,
                )
            )
        return items

    def sync_orders(
        self,
        location_external_id: str,
        start_date: date,
        end_date: date,
    ) -> list[POSOrder]:
        body = {
            "location_ids": [location_external_id],
            "query": {
                "filter": {
                    "date_time_filter": {
                        "created_at": {
                            "start_at": f"{start_date.isoformat()}T00:00:00Z",
                            "end_at": f"{end_date.isoformat()}T23:59:59Z",
                        }
                    }
                }
            },
        }
        data = self._post("/v2/orders/search", body)
        orders = []
        for raw_order in data.get("orders", []):
            lines = []
            for line in raw_order.get("line_items", []):
                qty_str = line.get("quantity", "1")
                try:
                    qty = float(qty_str)
                except (ValueError, TypeError):
                    qty = 1.0

                total_money = line.get("total_money", {})
                total = (
                    (total_money.get("amount", 0) / 100.0) if total_money.get("amount") else None
                )
                lines.append(
                    POSOrderLine(
                        item_external_id=line.get("catalog_object_id", ""),
                        item_name=line.get("name", "Unknown"),
                        quantity=qty,
                        total=total,
                    )
                )

            created_at_str = raw_order.get("created_at", "")
            try:
                order_dt = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
                order_date = order_dt.date()
            except (ValueError, AttributeError):
                order_date = start_date

            orders.append(
                POSOrder(
                    external_id=raw_order["id"],
                    location_external_id=raw_order.get("location_id", location_external_id),
                    order_date=order_date,
                    lines=lines,
                    raw_payload=raw_order,
                )
            )
        return orders

    def handle_webhook(self, payload: dict[str, Any]) -> None:
        event_type = payload.get("type", "")
        logger.info("Square webhook received: type=%s", event_type)
