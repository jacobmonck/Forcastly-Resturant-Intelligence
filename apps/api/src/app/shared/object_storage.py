"""
Thin boto3 wrapper for S3-compatible object storage.

Backend in dev is SeaweedFS (S3 gateway on :8333); in prod the same client
talks to real AWS S3 — just set `S3_ENDPOINT_URL=""` so boto3 uses its default
endpoint resolution.

Why a wrapper at all
--------------------
* Lazy, process-cached client. boto3 sessions are heavy to construct; we make
  one per worker/api process.
* Auto-create the model bucket on first use. SeaweedFS doesn't require it but
  using `head_bucket` first keeps the contract uniform with real S3 where the
  bucket must exist.
* Tolerate intermittent SeaweedFS races at container startup (S3 port opens
  before identities are loaded) with a short retry on get/put.
"""

from __future__ import annotations

import io
import logging
import time
from functools import lru_cache
from typing import TYPE_CHECKING

from app.config import get_settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client  # type: ignore[import-not-found]
else:
    S3Client = object  # runtime stand-in; boto3 client is duck-typed anyway

logger = logging.getLogger(__name__)


@lru_cache
def get_s3_client() -> S3Client:
    """Process-cached boto3 S3 client pointing at the configured endpoint."""
    import boto3
    from botocore.config import Config

    settings = get_settings()
    endpoint = settings.s3_endpoint_url or None  # empty string => AWS default

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        # SeaweedFS expects path-style addressing (bucket in the path, not the
        # hostname). Real AWS S3 accepts either, so this is a safe default.
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def ensure_bucket(bucket: str | None = None) -> str:
    """Make sure the bucket exists, creating it if not. Returns the name."""
    from botocore.exceptions import ClientError

    settings = get_settings()
    name = bucket or settings.s3_bucket_models
    s3 = get_s3_client()

    try:
        s3.head_bucket(Bucket=name)
        return name
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code", "")
        if code not in ("404", "NoSuchBucket", "NotFound"):
            raise

    # Race-tolerant create: another worker may have created it between our
    # head_bucket and create_bucket calls.
    try:
        s3.create_bucket(Bucket=name)
        logger.info("Created object-storage bucket %s", name)
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code", "")
        if code not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            raise
    return name


def put_bytes(key: str, data: bytes, bucket: str | None = None) -> str:
    """Upload bytes under `key`. Returns the canonical s3:// URI."""
    name = ensure_bucket(bucket)
    s3 = get_s3_client()
    s3.put_object(Bucket=name, Key=key, Body=data)
    return f"s3://{name}/{key}"


def get_bytes(key: str, bucket: str | None = None, retries: int = 2) -> bytes:
    """Download bytes for `key`. Retries the SeaweedFS startup race a couple times."""
    from botocore.exceptions import ClientError, EndpointConnectionError

    name = bucket or get_settings().s3_bucket_models
    s3 = get_s3_client()
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = s3.get_object(Bucket=name, Key=key)
            body = resp["Body"]
            try:
                return body.read()
            finally:
                body.close()
        except (ClientError, EndpointConnectionError) as e:
            last_exc = e
            if attempt < retries:
                time.sleep(0.2 * (attempt + 1))
                continue
            raise
    # Unreachable but keeps mypy happy.
    raise RuntimeError(f"unreachable; last_exc={last_exc}")


def delete_key(key: str, bucket: str | None = None) -> None:
    """Best-effort delete. We don't raise on missing keys — cleanup is a hint, not a guarantee."""
    from botocore.exceptions import ClientError

    name = bucket or get_settings().s3_bucket_models
    s3 = get_s3_client()
    try:
        s3.delete_object(Bucket=name, Key=key)
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code", "")
        if code not in ("NoSuchKey", "404"):
            raise


def open_byte_buffer(data: bytes) -> io.BytesIO:
    """Tiny helper so callers can hand a BytesIO to joblib/pickle uniformly."""
    return io.BytesIO(data)
