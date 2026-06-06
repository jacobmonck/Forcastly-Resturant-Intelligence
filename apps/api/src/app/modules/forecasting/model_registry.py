"""
Model registry — coordinates `trained_models` rows with the actual bytes in
object storage.

Public surface
--------------
* `get_active_model(business_id, model_kind, db)` — registry row + None-safe
* `load_active_bundle(business_id, model_kind, db)` — fetches the bytes from
  S3 and deserializes for the requested engine
* `register_new_version(...)` — uploads bytes, writes the new row, deactivates
  the previous active row in the same (business, model_kind) slot
* `list_for_business(business_id, db)` — registry rows, newest first
* `record_drift_baseline(model, wape)` — denormalised wape used by the drift checker

The storage_uri schema is `s3://{bucket}/{model_kind}/{business_id}/{model_id}.{ext}`.
We always derive the key from the registry row's UUID so the bytes and the row
are atomically associated — no orphan keys, no orphan rows we can't find.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.modules.forecasting.models import TrainedModel
from app.shared import object_storage
from app.shared.timestamps import utcnow

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Extension used for the persisted artifact, per model_kind. New kinds add a
# row here when they're plugged in (e.g. "chronos_lora" → ".tar.gz").
_EXTENSION_BY_KIND: dict[str, str] = {
    "lightgbm": "joblib",
}


def storage_key_for(model_kind: str, business_id: uuid.UUID, model_id: uuid.UUID) -> str:
    """Deterministic S3 key for this registry row's artifact."""
    ext = _EXTENSION_BY_KIND.get(model_kind, "bin")
    return f"{model_kind}/{business_id}/{model_id}.{ext}"


def storage_uri_for(model_kind: str, business_id: uuid.UUID, model_id: uuid.UUID) -> str:
    """Canonical s3://… URI for display + audit."""
    bucket = get_settings().s3_bucket_models
    return f"s3://{bucket}/{storage_key_for(model_kind, business_id, model_id)}"


def get_active_model(
    business_id: uuid.UUID,
    model_kind: str,
    db: Session,
) -> TrainedModel | None:
    """Return the single active registry row for (business, kind), or None."""
    stmt = (
        select(TrainedModel)
        .where(
            TrainedModel.business_id == business_id,
            TrainedModel.model_kind == model_kind,
            TrainedModel.is_active.is_(True),
        )
        .order_by(TrainedModel.trained_at.desc())
        .limit(1)
    )
    return db.scalar(stmt)


def load_active_bundle(
    business_id: uuid.UUID,
    model_kind: str,
    db: Session,
) -> dict | None:
    """Fetch + deserialize the active bundle bytes. Returns None if absent or unreadable.

    Storage failures are non-fatal here — the caller (engine factory) treats
    a None as "no persisted model, fall back to on-the-fly training". We log
    the error so it's investigable but we don't take a forecast offline because
    SeaweedFS is having a moment.
    """
    row = get_active_model(business_id, model_kind, db)
    if row is None:
        return None
    key = storage_key_for(model_kind, business_id, row.id)
    try:
        data = object_storage.get_bytes(key)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Could not fetch persisted model bytes for biz=%s kind=%s key=%s: %s",
            business_id, model_kind, key, exc,
        )
        return None
    return _deserialize_for_kind(model_kind, data)


def register_new_version(
    *,
    business_id: uuid.UUID,
    model_kind: str,
    bundle: dict,
    bundle_bytes: bytes,
    training_start_date: date | None,
    training_end_date: date | None,
    baseline_wape: float | None,
    metrics_json: dict | None,
    db: Session,
) -> TrainedModel:
    """Atomic-ish promotion of a new model.

    Steps:
      1. Reserve a TrainedModel UUID (gives us a stable storage key).
      2. Upload bytes to S3 first — if this fails the registry stays clean.
      3. Deactivate prior active rows (still readable; just not picked up).
      4. Insert the new row as active and commit.

    There's a tiny window between step 3 and 4 where no row is active for
    that (business, kind) — predict() during that window falls back to
    on-the-fly training, which is the safe degradation.
    """
    new_id = uuid.uuid4()
    storage_uri = storage_uri_for(model_kind, business_id, new_id)
    key = storage_key_for(model_kind, business_id, new_id)

    object_storage.put_bytes(key, bundle_bytes)

    # Deactivate prior versions atomically with insert below.
    prior_active = db.scalars(
        select(TrainedModel).where(
            TrainedModel.business_id == business_id,
            TrainedModel.model_kind == model_kind,
            TrainedModel.is_active.is_(True),
        )
    ).all()
    for old in prior_active:
        old.is_active = False

    version_label = bundle.get("trained_at") or utcnow().isoformat()

    row = TrainedModel(
        id=new_id,
        business_id=business_id,
        model_kind=model_kind,
        version=str(version_label),
        storage_uri=storage_uri,
        training_start_date=training_start_date,
        training_end_date=training_end_date,
        trained_at=_parse_iso_datetime(bundle.get("trained_at")) or utcnow(),
        baseline_wape=baseline_wape,
        metrics_json=metrics_json,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    logger.info(
        "Registered new %s model for biz=%s id=%s baseline_wape=%s",
        model_kind, business_id, row.id, baseline_wape,
    )
    return row


def list_for_business(business_id: uuid.UUID, db: Session) -> list[TrainedModel]:
    """All registered model versions for a business, newest first."""
    stmt = (
        select(TrainedModel)
        .where(TrainedModel.business_id == business_id)
        .order_by(TrainedModel.trained_at.desc())
    )
    return list(db.scalars(stmt).all())


# ── kind-aware (de)serialization ─────────────────────────────────────────


def _deserialize_for_kind(model_kind: str, data: bytes) -> dict | None:
    if model_kind == "lightgbm":
        from app.modules.forecasting.engine.lightgbm_engine import deserialize_bundle

        try:
            return deserialize_bundle(data)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to deserialize LightGBM bundle: %s", exc)
            return None
    # Future: "chronos_lora" → unpack tarball into a temp dir and return paths
    logger.warning("Unknown model_kind=%s — cannot deserialize.", model_kind)
    return None


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
