from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.modules.email.models import EmailMessage
from app.modules.forecasting.models import ForecastResult
from app.modules.forecasting.repository import ForecastJobRepository
from app.modules.inventory.repository import InventoryRepository
from app.modules.items.models import Item
from app.modules.notifications.models import Notification
from app.modules.ordering.repository import OrderRepository
from app.modules.pos_integrations.models import POSConnection, POSSyncRun
from app.modules.recipes.repository import RecipeRepository
from app.modules.weather.models import CovariateObservation
from app.modules.weather.service import WEATHER_KINDS
from app.shared.timestamps import utcnow

from .schemas import (
    DashboardSummaryOut,
    DemandForecastPoint,
    ForecastJobSummary,
    IntegrationHealth,
    JobStatusCounts,
    NotificationSummary,
    PendingSupplierOrderSummary,
    TopRiskItem,
)

PENDING_ORDER_STATUSES = ("draft", "approved")
WASTE_FACTOR = 2.0
TOP_ITEMS_LIMIT = 5
RECENT_NOTIFICATIONS_LIMIT = 5
PENDING_ORDERS_LIMIT = 5


class DashboardService:
    """Cross-module aggregation for the main /dashboard view.

    Each summary section is computed independently so partial data still
    renders — e.g., a business without a completed forecast still gets
    integration health, notifications, and pending orders.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.forecast_repo = ForecastJobRepository(db)
        self.order_repo = OrderRepository(db)
        self.inventory_repo = InventoryRepository(db)
        self.recipe_repo = RecipeRepository(db)
        self.settings = get_settings()

    def get_summary(self, business_id: uuid.UUID) -> DashboardSummaryOut:
        latest_job = self.forecast_repo.get_latest_completed(business_id)
        latest_summary = (
            ForecastJobSummary(
                id=latest_job.id,
                status=latest_job.status,
                horizon_days=latest_job.horizon_days,
                forecast_start_date=latest_job.forecast_start_date,
                forecast_end_date=latest_job.forecast_end_date,
                completed_at=latest_job.completed_at,
                queued_at=latest_job.queued_at,
            )
            if latest_job
            else None
        )

        forecast_results: list[ForecastResult] = []
        if latest_job:
            forecast_results = list(
                self.db.scalars(
                    select(ForecastResult).where(
                        ForecastResult.forecast_job_id == latest_job.id,
                        ForecastResult.business_id == business_id,
                    )
                ).all()
            )

        upcoming_demand = self._aggregate_demand(forecast_results)
        top_items = self._top_high_demand_items(business_id, forecast_results)
        stockout_count, waste_count = self._inventory_risk_counts(business_id, forecast_results)

        pending_orders, pending_count = self._pending_supplier_orders(business_id)
        unread_count, recent_notifs = self._notification_summary(business_id)
        integrations = self._integration_health(business_id)

        return DashboardSummaryOut(
            business_id=business_id,
            generated_at=utcnow(),
            latest_forecast=latest_summary,
            forecast_job_counts=self._forecast_job_counts(business_id),
            upcoming_demand=upcoming_demand,
            top_high_demand_items=top_items,
            stockout_risk_count=stockout_count,
            waste_risk_count=waste_count,
            pending_supplier_orders=pending_orders,
            pending_supplier_order_count=pending_count,
            unread_notification_count=unread_count,
            recent_notifications=recent_notifs,
            integrations=integrations,
        )

    # ── helpers ───────────────────────────────────────────────────────────────

    def _forecast_job_counts(self, business_id: uuid.UUID) -> JobStatusCounts:
        from app.modules.forecasting.models import ForecastJob

        stmt = (
            select(ForecastJob.status, func.count())
            .where(ForecastJob.business_id == business_id)
            .group_by(ForecastJob.status)
        )
        counts = JobStatusCounts()
        for status, count in self.db.execute(stmt).all():
            if hasattr(counts, status):
                setattr(counts, status, int(count))
        return counts

    def _aggregate_demand(
        self, results: list[ForecastResult]
    ) -> list[DemandForecastPoint]:
        by_date: dict = defaultdict(lambda: [0.0, 0.0, 0.0])
        for r in results:
            agg = by_date[r.date]
            agg[0] += r.predicted_units_expected
            agg[1] += r.predicted_units_low
            agg[2] += r.predicted_units_high
        return [
            DemandForecastPoint(
                date=d, expected_units=v[0], low_units=v[1], high_units=v[2]
            )
            for d, v in sorted(by_date.items())
        ]

    def _top_high_demand_items(
        self,
        business_id: uuid.UUID,
        results: list[ForecastResult],
    ) -> list[TopRiskItem]:
        # Aggregate across the forecast horizon per (item, location) so a
        # single high day doesn't dominate.
        by_pair: dict = defaultdict(lambda: [0.0, 0.0, 0.0])
        for r in results:
            agg = by_pair[(r.item_id, r.location_id)]
            agg[0] += r.predicted_units_expected
            agg[1] += r.predicted_units_low
            agg[2] += r.predicted_units_high

        ranked = sorted(by_pair.items(), key=lambda kv: kv[1][0], reverse=True)[:TOP_ITEMS_LIMIT]
        if not ranked:
            return []
        item_ids = list({pair[0] for pair, _ in ranked})
        items_by_id = {
            i.id: i
            for i in self.db.scalars(
                select(Item).where(Item.id.in_(item_ids), Item.business_id == business_id)
            ).all()
        }

        out: list[TopRiskItem] = []
        for (item_id, location_id), (exp, low, high) in ranked:
            item = items_by_id.get(item_id)
            out.append(
                TopRiskItem(
                    item_id=item_id,
                    location_id=location_id,
                    item_name=item.name if item else None,
                    expected_units=exp,
                    low_units=low,
                    high_units=high,
                    uncertainty=max(0.0, high - low),
                )
            )
        return out

    def _inventory_risk_counts(
        self,
        business_id: uuid.UUID,
        results: list[ForecastResult],
    ) -> tuple[int, int]:
        """Translate forecast → ingredient demand → compare to inventory.

        Stockout risk: predicted ingredient demand over the horizon exceeds
        the latest snapshot at that location.

        Waste risk: snapshot quantity exceeds ``WASTE_FACTOR ×`` predicted
        demand — i.e., probably overstocked.
        """
        if not results:
            return 0, 0

        item_ids = list({r.item_id for r in results})
        recipes = self.recipe_repo.get_by_item_ids(item_ids, business_id)
        recipe_by_item = {r.item_id: r for r in recipes}

        # ingredient demand per (location, ingredient)
        demand: dict = defaultdict(float)
        ingredient_ids_by_location: dict = defaultdict(set)
        for r in results:
            recipe = recipe_by_item.get(r.item_id)
            if not recipe or recipe.yield_units <= 0:
                continue
            for comp in recipe.components:
                units = r.predicted_units_expected * (comp.quantity / recipe.yield_units)
                demand[(r.location_id, comp.ingredient_id)] += units
                ingredient_ids_by_location[r.location_id].add(comp.ingredient_id)

        if not demand:
            return 0, 0

        stockout = waste = 0
        for location_id, ingredient_ids in ingredient_ids_by_location.items():
            inv_map = self.inventory_repo.get_latest_for_location(
                business_id=business_id,
                location_id=location_id,
                ingredient_ids=list(ingredient_ids),
            )
            for ing_id in ingredient_ids:
                d = demand[(location_id, ing_id)]
                snap = inv_map.get(ing_id)
                on_hand = snap.quantity_on_hand if snap else 0.0
                if d > on_hand:
                    stockout += 1
                elif on_hand > d * WASTE_FACTOR and d > 0:
                    waste += 1
        return stockout, waste

    def _pending_supplier_orders(
        self, business_id: uuid.UUID
    ) -> tuple[list[PendingSupplierOrderSummary], int]:
        items, total = self.order_repo.list_supplier_orders(
            business_id,
            status=None,
            offset=0,
            limit=PENDING_ORDERS_LIMIT,
        )
        # Filter to pending-ish statuses but keep ordering from the repo.
        pending = [o for o in items if o.status in PENDING_ORDER_STATUSES]
        count = self.order_repo.count_pending_supplier_orders(business_id)
        return (
            [
                PendingSupplierOrderSummary(
                    id=o.id,
                    supplier_id=o.supplier_id,
                    location_id=o.location_id,
                    status=o.status,
                    total_amount=o.total_amount,
                    created_at=o.created_at,
                )
                for o in pending
            ],
            count,
        )

    def _notification_summary(
        self, business_id: uuid.UUID
    ) -> tuple[int, list[NotificationSummary]]:
        unread = (
            self.db.scalar(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.business_id == business_id,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )
        recent = list(
            self.db.scalars(
                select(Notification)
                .where(Notification.business_id == business_id)
                .order_by(Notification.created_at.desc())
                .limit(RECENT_NOTIFICATIONS_LIMIT)
            ).all()
        )
        return int(unread), [
            NotificationSummary(
                id=n.id,
                kind=n.kind,
                title=n.title,
                body=n.body,
                is_read=n.is_read,
                reference_type=n.reference_type,
                reference_id=n.reference_id,
                created_at=n.created_at,
            )
            for n in recent
        ]

    def _integration_health(self, business_id: uuid.UUID) -> IntegrationHealth:
        # POS
        pos_conn = self.db.scalar(
            select(POSConnection)
            .where(POSConnection.business_id == business_id, POSConnection.is_active.is_(True))
            .order_by(POSConnection.created_at.desc())
            .limit(1)
        )
        pos_failures = (
            self.db.scalar(
                select(func.count())
                .select_from(POSSyncRun)
                .where(
                    POSSyncRun.business_id == business_id,
                    POSSyncRun.status == "failed",
                )
            )
            or 0
        )

        # Weather: count locations with at least one weather observation, vs
        # active locations missing lat/lon.
        from app.modules.locations.models import Location

        active_locations = list(
            self.db.scalars(
                select(Location).where(
                    Location.business_id == business_id, Location.is_active.is_(True)
                )
            ).all()
        )
        missing_coords = sum(
            1 for loc in active_locations if loc.latitude is None or loc.longitude is None
        )

        located_ids = [loc.id for loc in active_locations]
        with_coverage = 0
        if located_ids:
            covered_stmt = (
                select(CovariateObservation.location_id)
                .where(
                    CovariateObservation.business_id == business_id,
                    CovariateObservation.location_id.in_(located_ids),
                    CovariateObservation.kind.in_(WEATHER_KINDS),
                )
                .distinct()
            )
            with_coverage = len(list(self.db.scalars(covered_stmt).all()))

        # Email
        provider = self.settings.email_provider
        if provider == "resend":
            email_configured = bool(self.settings.resend_api_key)
        elif provider == "postmark":
            email_configured = bool(self.settings.postmark_api_key)
        else:
            email_configured = True
        email_failures = (
            self.db.scalar(
                select(func.count())
                .select_from(EmailMessage)
                .where(
                    EmailMessage.business_id == business_id,
                    EmailMessage.status == "failed",
                )
            )
            or 0
        )

        return IntegrationHealth(
            pos_connected=pos_conn is not None,
            pos_last_sync_at=pos_conn.last_sync_at if pos_conn else None,
            pos_recent_failures=int(pos_failures),
            weather_provider="open_meteo",
            weather_locations_with_coverage=with_coverage,
            weather_locations_missing_coordinates=missing_coords,
            email_provider=provider,
            email_configured=email_configured,
            email_recent_failures=int(email_failures),
        )
