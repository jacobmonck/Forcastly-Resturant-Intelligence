"""
Symmetric encryption for at-rest secrets (POS tokens, future API keys).

Single Fernet instance derived from ``settings.secret_key`` — that key is
already protected at the deployment-secret level, and rotating it would
already require a redeploy, so we use it directly rather than maintaining
a separate ``ENCRYPTION_KEY`` env var.

Fernet itself is AES-128-CBC + HMAC-SHA256 with a random IV per
encryption. Forge resistance and timing-safe verification come from the
library; we just need to produce its 32-byte URL-safe base64 key shape.

``encrypt`` always produces a new ciphertext (random IV). ``decrypt``
tolerates legacy plaintext rows by falling back when the input clearly
isn't a Fernet token — that lets the C2 migration roll out without an
all-at-once re-encrypt step. Logs a warning so the legacy rows can be
flushed out of the system later.
"""

from __future__ import annotations

import base64
import hashlib
import logging
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings

logger = logging.getLogger(__name__)

# Fernet tokens always start with ``gAAAAA`` (version byte 0x80 base64-encoded).
# Anything else is treated as legacy plaintext.
_FERNET_PREFIX = "gAAAAA"


@lru_cache
def _get_fernet() -> Fernet:
    secret = get_settings().secret_key.encode("utf-8")
    # SHA-256 → 32 bytes → urlsafe-base64 → 44-char Fernet key. This is
    # deterministic: every process derives the same key from the same
    # SECRET_KEY env var, so ciphertexts round-trip across workers.
    key = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(key)


def encrypt_str(plaintext: str) -> str:
    """Encrypt a string. Output is the Fernet token (str, ASCII-safe)."""
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_str(value: str | None) -> str | None:
    """Decrypt a Fernet token; pass legacy plaintext through with a warning.

    Returns None for None/empty input. Raises ``InvalidToken`` only when
    the value clearly looks like a Fernet token but is corrupt/tampered —
    callers can then surface a 400 instead of silently using bad data.
    """
    if not value:
        return None
    if not value.startswith(_FERNET_PREFIX):
        # Legacy plaintext row written before the C2 fix. Use it, but
        # surface that this row should be rotated.
        logger.warning(
            "Decrypting legacy plaintext secret — rotate this credential."
        )
        return value
    try:
        return _get_fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken:
        # Fernet-shaped but unverifiable — the secret_key changed or the
        # ciphertext is corrupt. Don't fall through to "treat as plaintext"
        # because that would let an attacker who can write the column
        # smuggle plaintext values past the encryption layer.
        raise
