"""Tests for the Fernet-backed at-rest encryption helper."""

from __future__ import annotations

import pytest
from cryptography.fernet import InvalidToken

from app.shared import crypto


@pytest.fixture(autouse=True)
def _reset_fernet_cache():
    """Ensure each test gets a fresh Fernet instance — the lru_cache survives
    monkeypatched SECRET_KEY changes otherwise."""
    crypto._get_fernet.cache_clear()
    yield
    crypto._get_fernet.cache_clear()


def test_round_trip():
    ciphertext = crypto.encrypt_str("hello world")
    assert ciphertext != "hello world"
    assert crypto.encrypt_str("hello world") != ciphertext  # random IV
    assert crypto.decrypt_str(ciphertext) == "hello world"


def test_empty_string_passes_through():
    assert crypto.encrypt_str("") == ""
    assert crypto.decrypt_str("") is None
    assert crypto.decrypt_str(None) is None


def test_legacy_plaintext_decrypts_to_itself(caplog):
    # Anything not starting with the Fernet prefix is treated as legacy
    # plaintext from before the encryption migration.
    with caplog.at_level("WARNING"):
        result = crypto.decrypt_str("legacy-plaintext-not-a-fernet-token")
    assert result == "legacy-plaintext-not-a-fernet-token"
    assert "legacy plaintext" in caplog.text.lower()


def test_tampered_fernet_token_raises(monkeypatch):
    ciphertext = crypto.encrypt_str("payload")
    # Flip a byte in the middle so the Fernet prefix is preserved but the
    # HMAC fails — must raise rather than silently fall through to "treat
    # as plaintext", otherwise an attacker who can write the column could
    # smuggle plaintext past the encryption layer.
    tampered = ciphertext[:-2] + ("AA" if ciphertext[-2:] != "AA" else "BB")
    with pytest.raises(InvalidToken):
        crypto.decrypt_str(tampered)


def test_secret_key_change_breaks_existing_ciphertexts(monkeypatch):
    """Changing SECRET_KEY invalidates existing ciphertexts.

    Documents the rotation cost — operators need to re-encrypt POS tokens
    after rotating the application secret.
    """
    from app.config import get_settings

    ciphertext = crypto.encrypt_str("payload")
    monkeypatch.setenv("SECRET_KEY", "a-completely-different-secret-value")
    get_settings.cache_clear()
    crypto._get_fernet.cache_clear()
    try:
        with pytest.raises(InvalidToken):
            crypto.decrypt_str(ciphertext)
    finally:
        get_settings.cache_clear()
