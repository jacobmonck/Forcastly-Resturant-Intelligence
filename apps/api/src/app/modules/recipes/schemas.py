from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class IngredientCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    unit: str = Field(..., min_length=1, max_length=50)
    external_ref: str | None = None


class IngredientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    unit: str | None = Field(default=None, min_length=1, max_length=50)
    external_ref: str | None = None


class IngredientOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    unit: str
    external_ref: str | None
    created_at: datetime


class RecipeComponentIn(BaseModel):
    ingredient_id: uuid.UUID
    quantity: float = Field(..., gt=0)
    unit: str


class RecipeCreate(BaseModel):
    item_id: uuid.UUID
    name: str
    yield_units: float = 1.0
    components: list[RecipeComponentIn]


class RecipeUpdate(BaseModel):
    """Update a recipe in place.

    If ``components`` is provided, it replaces the existing component list
    atomically — the frontend recipe editor sends the full edited list.
    """

    name: str | None = Field(default=None, min_length=1, max_length=255)
    yield_units: float | None = Field(default=None, gt=0)
    components: list[RecipeComponentIn] | None = None


class RecipeComponentOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    ingredient_id: uuid.UUID
    quantity: float
    unit: str


class RecipeOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    item_id: uuid.UUID
    name: str
    yield_units: float
    components: list[RecipeComponentOut] = []
    created_at: datetime
