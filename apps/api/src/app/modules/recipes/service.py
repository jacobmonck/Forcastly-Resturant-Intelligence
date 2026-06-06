from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.exceptions import ConflictError, NotFoundError
from app.modules.recipes.models import Ingredient, Recipe, RecipeComponent
from app.modules.recipes.repository import IngredientRepository, RecipeRepository
from app.modules.recipes.schemas import (
    IngredientCreate,
    IngredientUpdate,
    RecipeCreate,
    RecipeUpdate,
)
from app.shared.timestamps import utcnow


class IngredientService:
    def __init__(self, db: Session) -> None:
        self.repo = IngredientRepository(db)

    def create(self, business_id: uuid.UUID, payload: IngredientCreate) -> Ingredient:
        ingredient = Ingredient(
            business_id=business_id,
            name=payload.name,
            unit=payload.unit,
            external_ref=payload.external_ref,
        )
        return self.repo.create(ingredient)

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 200
    ) -> tuple[list[Ingredient], int]:
        return self.repo.list_by_business(business_id, offset=offset, limit=limit)

    def get(self, ingredient_id: uuid.UUID, business_id: uuid.UUID) -> Ingredient:
        ing = self.repo.get_by_id(ingredient_id, business_id)
        if not ing:
            raise NotFoundError(f"Ingredient {ingredient_id} not found.")
        return ing

    def update(
        self,
        business_id: uuid.UUID,
        ingredient_id: uuid.UUID,
        payload: IngredientUpdate,
    ) -> Ingredient:
        ing = self.get(ingredient_id, business_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(ing, field, value)
        ing.updated_at = utcnow()
        return self.repo.save(ing)


class RecipeService:
    def __init__(self, db: Session) -> None:
        self.recipe_repo = RecipeRepository(db)
        self.ingredient_repo = IngredientRepository(db)
        self.db = db

    def create(self, business_id: uuid.UUID, payload: RecipeCreate) -> Recipe:
        existing = self.recipe_repo.get_by_item(payload.item_id, business_id)
        if existing:
            raise ConflictError(f"A recipe for item {payload.item_id} already exists.")

        recipe = Recipe(
            business_id=business_id,
            item_id=payload.item_id,
            name=payload.name,
            yield_units=payload.yield_units,
        )
        recipe = self.recipe_repo.create(recipe)

        for comp_in in payload.components:
            ingredient = self.ingredient_repo.get_by_id(comp_in.ingredient_id, business_id)
            if not ingredient:
                raise NotFoundError(f"Ingredient {comp_in.ingredient_id} not found.")
            comp = RecipeComponent(
                recipe_id=recipe.id,
                ingredient_id=comp_in.ingredient_id,
                business_id=business_id,
                quantity=comp_in.quantity,
                unit=comp_in.unit,
            )
            self.db.add(comp)

        self.db.flush()
        components = list(
            self.db.scalars(
                select(RecipeComponent).where(RecipeComponent.recipe_id == recipe.id)
            ).all()
        )
        set_committed_value(recipe, "components", components)
        return recipe

    def get_by_item(self, item_id: uuid.UUID, business_id: uuid.UUID) -> Recipe:
        recipe = self.recipe_repo.get_by_item(item_id, business_id)
        if not recipe:
            raise NotFoundError(f"No recipe found for item {item_id}.")
        return recipe

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 100
    ) -> tuple[list[Recipe], int]:
        return self.recipe_repo.list_by_business(business_id, offset=offset, limit=limit)

    def get(self, recipe_id: uuid.UUID, business_id: uuid.UUID) -> Recipe:
        recipe = self.recipe_repo.get_by_id(recipe_id, business_id)
        if not recipe:
            raise NotFoundError(f"Recipe {recipe_id} not found.")
        return recipe

    def update(
        self,
        business_id: uuid.UUID,
        recipe_id: uuid.UUID,
        payload: RecipeUpdate,
    ) -> Recipe:
        recipe = self.get(recipe_id, business_id)
        data = payload.model_dump(exclude_unset=True)
        new_components = data.pop("components", None)
        for field, value in data.items():
            setattr(recipe, field, value)
        recipe.updated_at = utcnow()

        if new_components is not None:
            # Validate each ingredient belongs to this business before mutating state.
            for comp_in in new_components:
                ingredient = self.ingredient_repo.get_by_id(comp_in["ingredient_id"], business_id)
                if not ingredient:
                    raise NotFoundError(
                        f"Ingredient {comp_in['ingredient_id']} not found."
                    )
            # Replace the component list atomically so the frontend can send the
            # full edited list and get matching server state back.
            self.db.execute(
                delete(RecipeComponent).where(RecipeComponent.recipe_id == recipe.id)
            )
            for comp_in in new_components:
                comp = RecipeComponent(
                    recipe_id=recipe.id,
                    ingredient_id=comp_in["ingredient_id"],
                    business_id=business_id,
                    quantity=comp_in["quantity"],
                    unit=comp_in["unit"],
                )
                self.db.add(comp)

        recipe = self.recipe_repo.save(recipe)
        components = list(
            self.db.scalars(
                select(RecipeComponent).where(RecipeComponent.recipe_id == recipe.id)
            ).all()
        )
        set_committed_value(recipe, "components", components)
        return recipe
