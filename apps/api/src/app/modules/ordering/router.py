from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.ordering.repository import OrderRepository
from app.modules.ordering.schemas import (
    OrderRecommendationCreate,
    OrderRecommendationOut,
    SupplierOrderOut,
)
from app.modules.ordering.service import OrderingEngine
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["ordering"])


@router.post(
    "/businesses/{business_id}/order-recommendations",
    response_model=OrderRecommendationOut,
    status_code=201,
)
def create_order_recommendation(
    business_id: uuid.UUID,
    payload: OrderRecommendationCreate,
    db: Session = Depends(get_db),
) -> OrderRecommendationOut:
    engine = OrderingEngine(db)
    rec = engine.generate_recommendation(
        business_id=business_id,
        forecast_job_id=payload.forecast_job_id,
        location_id=payload.location_id,
        delivery_date=payload.delivery_date,
    )
    # Serialize before commit while relationships are still loaded.
    out = OrderRecommendationOut.model_validate(rec)
    db.commit()
    return out


@router.get(
    "/businesses/{business_id}/order-recommendations",
    response_model=PaginatedResponse[OrderRecommendationOut],
)
def list_order_recommendations(
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrderRecommendationOut]:
    repo = OrderRepository(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = repo.list_recommendations(
        business_id,
        location_id=location_id,
        status=status,
        offset=params.offset,
        limit=params.limit,
    )
    return PaginatedResponse[OrderRecommendationOut].create(
        items=[OrderRecommendationOut.model_validate(r) for r in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/order-recommendations/{recommendation_id}",
    response_model=OrderRecommendationOut,
)
def get_order_recommendation(
    business_id: uuid.UUID,
    recommendation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> OrderRecommendationOut:
    engine = OrderingEngine(db)
    rec = engine.get_recommendation(recommendation_id, business_id)
    return OrderRecommendationOut.model_validate(rec)


@router.get(
    "/businesses/{business_id}/supplier-orders",
    response_model=PaginatedResponse[SupplierOrderOut],
)
def list_supplier_orders(
    business_id: uuid.UUID,
    status: str | None = None,
    supplier_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierOrderOut]:
    repo = OrderRepository(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = repo.list_supplier_orders(
        business_id,
        status=status,
        supplier_id=supplier_id,
        location_id=location_id,
        offset=params.offset,
        limit=params.limit,
    )
    return PaginatedResponse[SupplierOrderOut].create(
        items=[SupplierOrderOut.model_validate(o) for o in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/supplier-orders/{supplier_order_id}",
    response_model=SupplierOrderOut,
)
def get_supplier_order(
    business_id: uuid.UUID,
    supplier_order_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SupplierOrderOut:
    from app.exceptions import NotFoundError

    repo = OrderRepository(db)
    so = repo.get_supplier_order(supplier_order_id, business_id)
    if not so:
        raise NotFoundError(f"Supplier order {supplier_order_id} not found.")
    return SupplierOrderOut.model_validate(so)


@router.post(
    "/businesses/{business_id}/supplier-orders/{supplier_order_id}/approve",
    response_model=SupplierOrderOut,
)
def approve_supplier_order(
    business_id: uuid.UUID,
    supplier_order_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SupplierOrderOut:
    engine = OrderingEngine(db)
    so = engine.approve_order(supplier_order_id, business_id)
    db.commit()
    return SupplierOrderOut.model_validate(so)


@router.post(
    "/businesses/{business_id}/supplier-orders/{supplier_order_id}/send-email",
    response_model=dict,
)
def send_supplier_order_email(
    business_id: uuid.UUID,
    supplier_order_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    from app.exceptions import ValidationError
    from app.modules.email.service import EmailService
    from app.modules.ordering.repository import OrderRepository

    repo = OrderRepository(db)
    so = repo.get_supplier_order(supplier_order_id, business_id)
    if not so:
        from app.exceptions import NotFoundError

        raise NotFoundError(f"Supplier order {supplier_order_id} not found.")

    if so.status != "approved":
        raise ValidationError("Only approved supplier orders can be emailed.")

    email_svc = EmailService(db)
    msg = email_svc.send_supplier_order(supplier_order_id)
    db.commit()
    return {"message_id": str(msg.id), "status": msg.status}
