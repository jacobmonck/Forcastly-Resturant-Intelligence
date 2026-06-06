#!/usr/bin/env python3
"""
Generate deterministic sample data for development and testing.

Usage:
    uv run python scripts/generate_sample_data.py
"""

from __future__ import annotations

import os
import random
import sys
import uuid
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ.setdefault("FORECAST_ENGINE", "test_mock")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://restaurant:restaurant@localhost:5432/restaurant_intelligence",
)

SEED = 42
random.seed(SEED)

import holidays as holidays_lib  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

# Import every model module so SQLAlchemy can resolve cross-module
# string-based relationship references during mapper configuration.
import app.modules.businesses.models  # noqa: F401,E402
import app.modules.email.models  # noqa: F401,E402
import app.modules.forecasting.models  # noqa: F401,E402
import app.modules.inventory.models  # noqa: F401,E402
import app.modules.items.models  # noqa: F401,E402
import app.modules.jobs.models  # noqa: F401,E402
import app.modules.locations.models  # noqa: F401,E402
import app.modules.notifications.models  # noqa: F401,E402
import app.modules.ordering.models  # noqa: F401,E402
import app.modules.pos_integrations.models  # noqa: F401,E402
import app.modules.recipes.models  # noqa: F401,E402
import app.modules.suppliers.models  # noqa: F401,E402
import app.modules.users.models  # noqa: F401,E402
import app.modules.weather.models  # noqa: F401,E402
from app.database import Base, get_engine, get_session_factory  # noqa: E402
from app.modules.businesses.models import Business  # noqa: E402
from app.modules.forecasting.models import SalesObservation  # noqa: E402
from app.modules.inventory.models import InventorySnapshot  # noqa: E402
from app.modules.items.models import Item, ItemLocation  # noqa: E402
from app.modules.locations.models import Location  # noqa: E402
from app.modules.recipes.models import Ingredient, Recipe, RecipeComponent  # noqa: E402
from app.modules.suppliers.models import Supplier, SupplierItem  # noqa: E402
from app.modules.weather.models import CovariateObservation  # noqa: E402

BUSINESSES = [
    {"name": "Golden Spoon Group", "slug": "golden-spoon", "timezone": "America/Chicago"},
    {"name": "Harbor Fresh Co", "slug": "harbor-fresh", "timezone": "America/Los_Angeles"},
]

LOCATIONS_PER_BIZ = [
    [
        {
            "name": "Downtown Chicago",
            "latitude": 41.8781,
            "longitude": -87.6298,
            "city": "Chicago",
            "state": "IL",
        },
        {
            "name": "Lincoln Park",
            "latitude": 41.9219,
            "longitude": -87.6477,
            "city": "Chicago",
            "state": "IL",
        },
    ],
    [
        {
            "name": "Santa Monica Pier",
            "latitude": 34.0099,
            "longitude": -118.4960,
            "city": "Santa Monica",
            "state": "CA",
        },
        {
            "name": "Venice Beach",
            "latitude": 33.9850,
            "longitude": -118.4695,
            "city": "Venice",
            "state": "CA",
        },
    ],
]

ITEMS = [
    # base_units = the item's "average" daily sales at a single location.
    # Sales for each (item, location, date) start from this stable baseline,
    # then get modulated by day-of-week, holiday, weather, promo, and a small
    # amount of Gaussian noise — so the series has real signal a forecast
    # engine can learn from.
    {"name": "Classic Burger", "unit": "each", "price": 12.99, "base_units": 45.0},
    {"name": "Cheese Burger", "unit": "each", "price": 13.99, "base_units": 55.0},
    {"name": "Veggie Burger", "unit": "each", "price": 11.99, "base_units": 25.0},
    {"name": "Chicken Sandwich", "unit": "each", "price": 10.99, "base_units": 40.0},
    {"name": "Fish & Chips", "unit": "each", "price": 14.99, "base_units": 30.0},
    {"name": "Caesar Salad", "unit": "each", "price": 9.99, "base_units": 20.0},
]

# Day-of-week multipliers (Mon..Sun). Tighter than a flat weekend boost so the
# model has a richer weekly pattern to learn.
DOW_MULTIPLIER = [0.85, 0.95, 1.00, 1.05, 1.20, 1.40, 1.30]

INGREDIENTS_DATA = [
    {"name": "Beef Patty", "unit": "kg"},
    {"name": "Burger Bun", "unit": "each"},
    {"name": "Cheddar Cheese", "unit": "kg"},
    {"name": "Veggie Patty", "unit": "each"},
    {"name": "Chicken Breast", "unit": "kg"},
    {"name": "Fish Fillet", "unit": "kg"},
    {"name": "Romaine Lettuce", "unit": "kg"},
    {"name": "Frozen Fries", "unit": "kg"},
]

RECIPE_COMPONENTS = {
    "Classic Burger": [("Beef Patty", 0.2, "kg"), ("Burger Bun", 1, "each")],
    "Cheese Burger": [
        ("Beef Patty", 0.2, "kg"),
        ("Burger Bun", 1, "each"),
        ("Cheddar Cheese", 0.05, "kg"),
    ],
    "Veggie Burger": [("Veggie Patty", 1, "each"), ("Burger Bun", 1, "each")],
    "Chicken Sandwich": [("Chicken Breast", 0.15, "kg"), ("Burger Bun", 1, "each")],
    "Fish & Chips": [("Fish Fillet", 0.2, "kg"), ("Frozen Fries", 0.15, "kg")],
    "Caesar Salad": [("Romaine Lettuce", 0.15, "kg")],
}


def generate_sales_pattern(
    base_units: float,
    item_name: str,
    location_idx: int,
    day_offset: int,
    weekday: int,
    is_holiday: bool,
    promotion: bool,
    temp_high_c: float,
) -> float:
    """
    Produce a sales figure that has *real, learnable* signal:

    base_units → stable item-level baseline
    × location offset  (each location has its own demand level)
    × day-of-week multiplier  (strong weekly cycle)
    × holiday/promo lifts
    × weather modifier  (hot weather hurts hot soup, helps salads, slight Δ otherwise)
    × slow trend  (modest growth over time)
    × Gaussian noise  (~6%)
    """
    # Per-(item, location) deterministic offset so the location matters but
    # both locations of the same item are still strongly correlated.
    loc_factor = 1.0 + 0.1 * (location_idx % 2 - 0.5) * 2  # 0.9 or 1.1
    rng = random.Random(SEED + day_offset + hash(item_name) % 10_000)

    sales = base_units * loc_factor
    sales *= DOW_MULTIPLIER[weekday]
    if is_holiday:
        sales *= 1.6
    if promotion:
        sales *= 1.25

    # Slow upward trend ~3% over 100 days, capped.
    sales *= 1.0 + min(0.10, day_offset * 0.0003)

    # Weather modifier — salads get a small lift when hot, soups would dip,
    # other items mostly indifferent. Simple rule keyed off item name.
    if "Salad" in item_name and temp_high_c >= 25:
        sales *= 1.0 + 0.015 * (temp_high_c - 25)
    elif "Soup" in item_name or "Chili" in item_name:
        if temp_high_c >= 25:
            sales *= max(0.6, 1.0 - 0.02 * (temp_high_c - 25))

    noise = rng.gauss(1.0, 0.06)
    return max(0.0, round(sales * noise, 1))


def main():
    engine = get_engine()
    Base.metadata.create_all(engine)

    factory = get_session_factory()
    with factory() as db:
        _generate(db)
        db.commit()
    print("Sample data generated successfully.")


RESEED = "--reseed" in sys.argv


def _generate(db: Session):
    us_holidays = holidays_lib.country_holidays("US")

    start_date = date(2026, 1, 1)
    end_date = date.today() - timedelta(days=1)
    future_end = date.today() + timedelta(days=30)

    for biz_idx, biz_data in enumerate(BUSINESSES):
        existing = db.query(Business).filter_by(slug=biz_data["slug"]).first()
        if existing is not None:
            if not RESEED:
                print(f"Skipping {biz_data['name']} (slug already seeded). Pass --reseed to overwrite.")
                continue
            print(f"Wiping existing business: {biz_data['name']}")
            # Cascade via the ondelete=CASCADE FKs already declared in the models.
            db.delete(existing)
            db.flush()
        print(f"Creating business: {biz_data['name']}")
        biz = Business(
            id=uuid.uuid4(),
            name=biz_data["name"],
            slug=biz_data["slug"],
            timezone=biz_data["timezone"],
        )
        db.add(biz)
        db.flush()

        biz_ingredients: dict[str, Ingredient] = {}
        for ing_data in INGREDIENTS_DATA:
            ing = Ingredient(
                id=uuid.uuid4(),
                business_id=biz.id,
                name=ing_data["name"],
                unit=ing_data["unit"],
            )
            db.add(ing)
            biz_ingredients[ing_data["name"]] = ing
        db.flush()

        supplier = Supplier(
            id=uuid.uuid4(),
            business_id=biz.id,
            name=f"{biz_data['name']} Primary Supplier",
            email="orders@supplier.example.com",
            order_lead_days=2,
        )
        db.add(supplier)
        db.flush()

        for ing in biz_ingredients.values():
            si = SupplierItem(
                id=uuid.uuid4(),
                supplier_id=supplier.id,
                ingredient_id=ing.id,
                business_id=biz.id,
                case_size=10.0 if ing.unit == "kg" else 24.0,
                case_unit=ing.unit,
                price_per_case=50.0,
                min_order_cases=1,
                is_preferred=True,
            )
            db.add(si)

        items = []
        for item_data in ITEMS:
            item = Item(
                id=uuid.uuid4(),
                business_id=biz.id,
                name=item_data["name"],
                unit=item_data["unit"],
                price=item_data["price"],
                is_forecastable=True,
            )
            db.add(item)
            items.append(item)
        db.flush()

        for item in items:
            if item.name in RECIPE_COMPONENTS:
                recipe = Recipe(
                    id=uuid.uuid4(),
                    business_id=biz.id,
                    item_id=item.id,
                    name=f"{item.name} Recipe",
                    yield_units=1.0,
                )
                db.add(recipe)
                db.flush()
                for ing_name, qty, unit in RECIPE_COMPONENTS[item.name]:
                    ing = biz_ingredients.get(ing_name)
                    if ing:
                        comp = RecipeComponent(
                            id=uuid.uuid4(),
                            recipe_id=recipe.id,
                            ingredient_id=ing.id,
                            business_id=biz.id,
                            quantity=qty,
                            unit=unit,
                        )
                        db.add(comp)

        locations = []
        for loc_data in LOCATIONS_PER_BIZ[biz_idx]:
            loc = Location(
                id=uuid.uuid4(),
                business_id=biz.id,
                name=loc_data["name"],
                city=loc_data["city"],
                state=loc_data["state"],
                country="US",
                timezone=biz_data["timezone"],
                latitude=loc_data["latitude"],
                longitude=loc_data["longitude"],
            )
            db.add(loc)
            locations.append(loc)
        db.flush()

        for loc_idx, loc in enumerate(locations):
            for item in items:
                il = ItemLocation(
                    id=uuid.uuid4(),
                    item_id=item.id,
                    location_id=loc.id,
                    business_id=biz.id,
                )
                db.add(il)

            for ing in biz_ingredients.values():
                snap = InventorySnapshot(
                    id=uuid.uuid4(),
                    business_id=biz.id,
                    location_id=loc.id,
                    ingredient_id=ing.id,
                    snapshot_date=date.today(),
                    quantity_on_hand=random.uniform(5.0, 50.0),
                    unit=ing.unit,
                )
                db.add(snap)

            current = start_date
            while current <= end_date:
                weekday = current.weekday()
                is_weekend = weekday >= 5
                is_holiday = current in us_holidays
                promo = random.random() < 0.05
                temp_high = random.uniform(-5, 30)

                for kind, float_v, bool_v in [
                    ("temp_high_c", temp_high, None),
                    ("temp_low_c", random.uniform(-15, 20), None),
                    ("precipitation_mm", max(0, random.gauss(2, 5)), None),
                    ("snowfall_mm", 0.0, None),
                    ("is_weekend", None, is_weekend),
                    ("is_holiday", None, is_holiday),
                    ("promotion_active", None, promo),
                    ("discount_pct", 15.0 if promo else 0.0, None),
                ]:
                    cov = CovariateObservation(
                        id=uuid.uuid4(),
                        business_id=biz.id,
                        location_id=loc.id,
                        date=current,
                        kind=kind,
                        float_value=float_v,
                        bool_value=bool_v,
                        source="sample_data",
                    )
                    db.add(cov)

                day_offset = (current - start_date).days
                for item_data, item in zip(ITEMS, items, strict=False):
                    units = generate_sales_pattern(
                        base_units=item_data["base_units"],
                        item_name=item_data["name"],
                        location_idx=loc_idx,
                        day_offset=day_offset,
                        weekday=weekday,
                        is_holiday=is_holiday,
                        promotion=promo,
                        temp_high_c=temp_high,
                    )
                    obs = SalesObservation(
                        id=uuid.uuid4(),
                        business_id=biz.id,
                        location_id=loc.id,
                        item_id=item.id,
                        date=current,
                        units_sold=units,
                        source="sample_data",
                    )
                    db.add(obs)

                current += timedelta(days=1)

            future_current = date.today()
            while future_current <= future_end:
                is_weekend = future_current.weekday() >= 5
                is_holiday = future_current in us_holidays
                promo = random.random() < 0.05

                for kind, float_v, bool_v in [
                    ("temp_high_c", random.uniform(10, 35), None),
                    ("temp_low_c", random.uniform(5, 25), None),
                    ("precipitation_mm", max(0, random.gauss(1, 3)), None),
                    ("snowfall_mm", 0.0, None),
                    ("is_weekend", None, is_weekend),
                    ("is_holiday", None, is_holiday),
                    ("promotion_active", None, promo),
                    ("discount_pct", 15.0 if promo else 0.0, None),
                ]:
                    cov = CovariateObservation(
                        id=uuid.uuid4(),
                        business_id=biz.id,
                        location_id=loc.id,
                        date=future_current,
                        kind=kind,
                        float_value=float_v,
                        bool_value=bool_v,
                        source="sample_data",
                    )
                    db.add(cov)

                future_current += timedelta(days=1)

            db.flush()
            print(f"  Generated data for location: {loc.name}")


if __name__ == "__main__":
    main()
