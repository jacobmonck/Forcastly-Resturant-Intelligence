from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.recipes.schemas import (
    IngredientCreate,
    IngredientOut,
    IngredientUpdate,
    RecipeCreate,
    RecipeOut,
    RecipeUpdate,
)
from app.modules.recipes.service import IngredientService, RecipeService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["recipes"])


@router.post("/businesses/{business_id}/ingredients", response_model=IngredientOut, status_code=201)
def create_ingredient(
    business_id: uuid.UUID,
    payload: IngredientCreate,
    db: Session = Depends(get_db),
) -> IngredientOut:
    svc = IngredientService(db)
    ing = svc.create(business_id, payload)
    db.commit()
    return IngredientOut.model_validate(ing)


@router.get(
    "/businesses/{business_id}/ingredients", response_model=PaginatedResponse[IngredientOut]
)
def list_ingredients(
    business_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[IngredientOut]:
    svc = IngredientService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_by_business(business_id, offset=params.offset, limit=params.limit)
    return PaginatedResponse[IngredientOut].create(
        items=[IngredientOut.model_validate(i) for i in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/ingredients/{ingredient_id}",
    response_model=IngredientOut,
)
def get_ingredient(
    business_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> IngredientOut:
    svc = IngredientService(db)
    return IngredientOut.model_validate(svc.get(ingredient_id, business_id))


@router.patch(
    "/businesses/{business_id}/ingredients/{ingredient_id}",
    response_model=IngredientOut,
)
def update_ingredient(
    business_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    payload: IngredientUpdate,
    db: Session = Depends(get_db),
) -> IngredientOut:
    svc = IngredientService(db)
    ing = svc.update(business_id, ingredient_id, payload)
    db.commit()
    return IngredientOut.model_validate(ing)


@router.post("/businesses/{business_id}/recipes", response_model=RecipeOut, status_code=201)
def create_recipe(
    business_id: uuid.UUID,
    payload: RecipeCreate,
    db: Session = Depends(get_db),
) -> RecipeOut:
    svc = RecipeService(db)
    recipe = svc.create(business_id, payload)
    out = RecipeOut.model_validate(recipe)
    db.commit()
    return out


@router.get("/businesses/{business_id}/recipes", response_model=PaginatedResponse[RecipeOut])
def list_recipes(
    business_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RecipeOut]:
    svc = RecipeService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_by_business(business_id, offset=params.offset, limit=params.limit)
    return PaginatedResponse[RecipeOut].create(
        items=[RecipeOut.model_validate(r) for r in items],
        total=total,
        params=params,
    )


@router.get("/businesses/{business_id}/items/{item_id}/recipe", response_model=RecipeOut)
def get_item_recipe(
    business_id: uuid.UUID,
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RecipeOut:
    svc = RecipeService(db)
    return RecipeOut.model_validate(svc.get_by_item(item_id, business_id))


@router.get("/businesses/{business_id}/recipes/{recipe_id}", response_model=RecipeOut)
def get_recipe(
    business_id: uuid.UUID,
    recipe_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RecipeOut:
    svc = RecipeService(db)
    return RecipeOut.model_validate(svc.get(recipe_id, business_id))


@router.patch("/businesses/{business_id}/recipes/{recipe_id}", response_model=RecipeOut)
def update_recipe(
    business_id: uuid.UUID,
    recipe_id: uuid.UUID,
    payload: RecipeUpdate,
    db: Session = Depends(get_db),
) -> RecipeOut:
    svc = RecipeService(db)
    recipe = svc.update(business_id, recipe_id, payload)
    out = RecipeOut.model_validate(recipe)
    db.commit()
    return out
