from __future__ import annotations

import math
import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import NotFoundError, ValidationError
from app.modules.forecasting.models import ForecastJob, ForecastResult
from app.modules.forecasting.repository import ForecastJobRepository
from app.modules.inventory.repository import InventoryRepository
from app.modules.ordering.models import OrderRecommendation, SupplierOrder, SupplierOrderLine
from app.modules.ordering.repository import OrderRepository
from app.modules.recipes.repository import RecipeRepository
from app.modules.suppliers.repository import SupplierItemRepository
from app.shared.timestamps import utcnow

SAFETY_STOCK_FACTOR = 0.10


class OrderingEngine:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.order_repo = OrderRepository(db)
        self.forecast_repo = ForecastJobRepository(db)
        self.recipe_repo = RecipeRepository(db)
        self.inventory_repo = InventoryRepository(db)
        self.supplier_item_repo = SupplierItemRepository(db)

    def generate_recommendation(
        self,
        business_id: uuid.UUID,
        forecast_job_id: uuid.UUID,
        location_id: uuid.UUID,
        delivery_date: date | None = None,
    ) -> OrderRecommendation:
        forecast_job = self.db.scalar(
            select(ForecastJob).where(
                ForecastJob.id == forecast_job_id,
                ForecastJob.business_id == business_id,
                ForecastJob.status == "completed",
            )
        )
        if not forecast_job:
            raise NotFoundError(f"Completed forecast job {forecast_job_id} not found.")

        forecast_results = self.db.scalars(
            select(ForecastResult).where(
                ForecastResult.forecast_job_id == forecast_job_id,
                ForecastResult.location_id == location_id,
                ForecastResult.business_id == business_id,
            )
        ).all()

        if not forecast_results:
            raise ValidationError(
                f"No forecast results found for location {location_id} in job {forecast_job_id}."
            )

        item_ids = list({r.item_id for r in forecast_results})
        recipes = self.recipe_repo.get_by_item_ids(item_ids, business_id)
        recipe_by_item: dict[uuid.UUID, Any] = {r.item_id: r for r in recipes}

        demand_by_ingredient: dict[uuid.UUID, float] = {}
        for result in forecast_results:
            recipe = recipe_by_item.get(result.item_id)
            if not recipe:
                continue
            for comp in recipe.components:
                ing_id = comp.ingredient_id
                units_per_item = comp.quantity / recipe.yield_units
                demand_by_ingredient[ing_id] = (
                    demand_by_ingredient.get(ing_id, 0.0)
                    + result.predicted_units_expected * units_per_item
                )

        ingredient_ids = list(demand_by_ingredient.keys())
        if not ingredient_ids:
            raise ValidationError(
                "No ingredients could be derived from forecast results and recipes."
            )

        inventory_map = self.inventory_repo.get_latest_for_location(
            business_id=business_id,
            location_id=location_id,
            ingredient_ids=ingredient_ids,
        )

        supplier_items = self.supplier_item_repo.get_all_for_ingredients(
            ingredient_ids, business_id
        )
        supplier_items_by_ingredient: dict[uuid.UUID, list[Any]] = {}
        for si in supplier_items:
            supplier_items_by_ingredient.setdefault(si.ingredient_id, []).append(si)

        rec = OrderRecommendation(
            business_id=business_id,
            forecast_job_id=forecast_job_id,
            location_id=location_id,
            recommendation_date=date.today(),
            delivery_date=delivery_date,
            status="draft",
        )
        rec = self.order_repo.create_recommendation(rec)

        orders_by_supplier: dict[uuid.UUID, list[SupplierOrderLine]] = {}
        order_by_supplier: dict[uuid.UUID, SupplierOrder] = {}

        for ing_id, total_demand in demand_by_ingredient.items():
            on_hand = 0.0
            inv_snap = inventory_map.get(ing_id)
            if inv_snap:
                on_hand = inv_snap.quantity_on_hand

            safety_stock = total_demand * SAFETY_STOCK_FACTOR
            net_need = max(0.0, total_demand + safety_stock - on_hand)

            if net_need <= 0:
                continue

            sis = supplier_items_by_ingredient.get(ing_id, [])
            if not sis:
                continue

            preferred = next((si for si in sis if si.is_preferred), sis[0])

            cases_needed = math.ceil(net_need / preferred.case_size)
            cases_needed = max(cases_needed, preferred.min_order_cases)

            total_units = cases_needed * preferred.case_size
            line_total = (preferred.price_per_case or 0.0) * cases_needed

            reason = (
                f"Forecasted demand requires {total_demand:.1f} {preferred.case_unit}; "
                f"{on_hand:.1f} on hand; "
                f"ordering {cases_needed} case(s) of {preferred.case_size} {preferred.case_unit}."
            )

            supplier_id = preferred.supplier_id
            if supplier_id not in order_by_supplier:
                so = SupplierOrder(
                    business_id=business_id,
                    recommendation_id=rec.id,
                    supplier_id=supplier_id,
                    location_id=location_id,
                    status="draft",
                )
                self.db.add(so)
                self.db.flush()
                order_by_supplier[supplier_id] = so
                orders_by_supplier[supplier_id] = []

            so = order_by_supplier[supplier_id]
            line = SupplierOrderLine(
                supplier_order_id=so.id,
                business_id=business_id,
                ingredient_id=ing_id,
                supplier_item_id=preferred.id,
                cases_to_order=cases_needed,
                case_size=preferred.case_size,
                case_unit=preferred.case_unit,
                total_units=total_units,
                price_per_case=preferred.price_per_case,
                line_total=line_total,
                reason=reason,
            )
            self.db.add(line)
            orders_by_supplier[supplier_id].append(line)

        for supplier_id, so in order_by_supplier.items():
            lines = orders_by_supplier.get(supplier_id, [])
            so.total_amount = sum((line.line_total or 0.0) for line in lines)

        self.db.flush()

        # Eager-populate the relationships so the response serializer can read
        # them without triggering a refresh after commit (noload defaults to None).
        from sqlalchemy.orm.attributes import set_committed_value

        for so in order_by_supplier.values():
            set_committed_value(so, "lines", orders_by_supplier.get(so.supplier_id, []))
        set_committed_value(rec, "supplier_orders", list(order_by_supplier.values()))

        return rec

    def approve_order(self, supplier_order_id: uuid.UUID, business_id: uuid.UUID) -> SupplierOrder:
        so = self.order_repo.get_supplier_order(supplier_order_id, business_id)
        if not so:
            raise NotFoundError(f"Supplier order {supplier_order_id} not found.")
        if so.status != "draft":
            raise ValidationError(f"Supplier order {supplier_order_id} is not in draft status.")
        so.status = "approved"
        so.approved_at = utcnow()
        self.db.flush()
        return so

    def get_recommendation(self, rec_id: uuid.UUID, business_id: uuid.UUID) -> OrderRecommendation:
        rec = self.order_repo.get_recommendation(rec_id, business_id)
        if not rec:
            raise NotFoundError(f"Order recommendation {rec_id} not found.")
        return rec
