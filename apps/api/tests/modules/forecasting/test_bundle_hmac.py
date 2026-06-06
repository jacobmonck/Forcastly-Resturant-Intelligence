"""Tests for the HMAC-protected bundle (de)serialization.

Closes the pickle-deserialization RCE: bundles without a valid HMAC must
be rejected before reaching ``joblib.load``.
"""

from __future__ import annotations

import io

import pytest

from app.modules.forecasting.engine.lightgbm_engine import (
    BUNDLE_SCHEMA_VERSION,
    deserialize_bundle,
    serialize_bundle,
)


def _stub_bundle() -> dict:
    return {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "model_kind": "lightgbm",
        "trained_at": "2026-06-05T00:00:00+00:00",
        "series_models": {},
        "feature_columns": [],
    }


def test_round_trip_succeeds():
    data = serialize_bundle(_stub_bundle())
    out = deserialize_bundle(data)
    assert out["model_kind"] == "lightgbm"
    assert "series_models" in out


def test_truncated_bundle_rejected():
    data = serialize_bundle(_stub_bundle())
    truncated = data[:10]
    with pytest.raises(ValueError, match="too small"):
        deserialize_bundle(truncated)


def test_tampered_payload_rejected():
    """If anyone with write access flips a byte in the payload, verify fails
    before joblib.load runs. This is the core protection: untrusted bytes
    never reach the pickle machinery."""
    data = bytearray(serialize_bundle(_stub_bundle()))
    # Flip a byte deep in the payload (past the HMAC prefix).
    data[100] ^= 0xFF
    with pytest.raises(ValueError, match="HMAC verification failed"):
        deserialize_bundle(bytes(data))


def test_legacy_pickle_without_hmac_rejected():
    """A pre-fix bundle written as raw joblib bytes (no HMAC prefix) must
    not be accepted — that's the threat model we're closing."""
    import joblib

    buf = io.BytesIO()
    joblib.dump(_stub_bundle(), buf, compress=3)
    raw = buf.getvalue()
    # No HMAC prefix → the first 32 bytes are interpreted as a (wrong)
    # HMAC and verification fails.
    with pytest.raises(ValueError, match="HMAC verification failed"):
        deserialize_bundle(raw)


def test_different_secret_invalidates_bundles(monkeypatch):
    """Bundles signed under one SECRET_KEY can't be loaded under another —
    rotating the secret intentionally invalidates the model registry's
    cached bytes."""
    from app.config import get_settings

    data = serialize_bundle(_stub_bundle())

    monkeypatch.setenv("SECRET_KEY", "another-secret-key-value-12345")
    get_settings.cache_clear()
    try:
        with pytest.raises(ValueError, match="HMAC verification failed"):
            deserialize_bundle(data)
    finally:
        get_settings.cache_clear()
