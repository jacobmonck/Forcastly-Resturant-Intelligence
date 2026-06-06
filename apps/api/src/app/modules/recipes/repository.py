from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.modules.recipes.models import Ingredient, Recipe


class IngredientRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, ingredient_id: uuid.UUID, business_id: uuid.UUID) -> Ingredient | None:
        stmt = select(Ingredient).where(
            Ingredient.id == ingredient_id, Ingredient.business_id == business_id
        )
        return self.db.scalar(stmt)

    def get_by_ids(self, ids: list[uuid.UUID], business_id: uuid.UUID) -> list[Ingredient]:
        stmt = select(Ingredient).where(
            Ingredient.id.in_(ids), Ingredient.business_id == business_id
        )
        return list(self.db.scalars(stmt).all())

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 200
    ) -> tuple[list[Ingredient], int]:
        count = (
            self.db.scalar(
                select(func.count())
                .select_from(Ingredient)
                .where(Ingredient.business_id == business_id)
            )
            or 0
        )
        stmt = (
            select(Ingredient)
            .where(Ingredient.business_id == business_id)
            .order_by(Ingredient.name)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), count

    def create(self, ingredient: Ingredient) -> Ingredient:
        self.db.add(ingredient)
        self.db.flush()
        self.db.refresh(ingredient)
        return ingredient

    def save(self, ingredient: Ingredient) -> Ingredient:
        self.db.flush()
        self.db.refresh(ingredient)
        return ingredient


class RecipeRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_item(self, item_id: uuid.UUID, business_id: uuid.UUID) -> Recipe | None:
        stmt = (
            select(Recipe)
            .options(selectinload(Recipe.components))
            .where(Recipe.item_id == item_id, Recipe.business_id == business_id)
        )
        return self.db.scalar(stmt)

    def get_by_id(self, recipe_id: uuid.UUID, business_id: uuid.UUID) -> Recipe | None:
        stmt = (
            select(Recipe)
            .options(selectinload(Recipe.components))
            .where(Recipe.id == recipe_id, Recipe.business_id == business_id)
        )
        return self.db.scalar(stmt)

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 100
    ) -> tuple[list[Recipe], int]:
        count = (
            self.db.scalar(
                select(func.count()).select_from(Recipe).where(Recipe.business_id == business_id)
            )
            or 0
        )
        stmt = (
            select(Recipe)
            .options(selectinload(Recipe.components))
            .where(Recipe.business_id == business_id)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), count

    def create(self, recipe: Recipe) -> Recipe:
        self.db.add(recipe)
        self.db.flush()
        self.db.refresh(recipe)
        return recipe

    def save(self, recipe: Recipe) -> Recipe:
        self.db.flush()
        self.db.refresh(recipe)
        return recipe

    def get_by_item_ids(self, item_ids: list[uuid.UUID], business_id: uuid.UUID) -> list[Recipe]:
        stmt = (
            select(Recipe)
            .options(selectinload(Recipe.components))
            .where(Recipe.item_id.in_(item_ids), Recipe.business_id == business_id)
        )
        return list(self.db.scalars(stmt).all())
