"""
Password hashing.

Uses the ``bcrypt`` library directly rather than via passlib — passlib's
bcrypt backend stopped working with bcrypt 4.x/5.x because it parses a
``__about__`` attribute that no longer exists, and the project has been
unmaintained since 2020. The bcrypt API is small enough that the wrapper
provided no real value.

bcrypt silently truncates passwords longer than 72 bytes; we hard-cap
input length at 128 chars (already enforced by the auth schemas) and
encode with UTF-8 to keep behavior consistent regardless of code points.
"""

from __future__ import annotations

import bcrypt

# Tune at module load so cost lives in one place. 12 is the conventional
# default; raise when CPU budget allows.
_ROUNDS = 12


def hash_password(password: str) -> str:
    salted = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=_ROUNDS))
    return salted.decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        # `hashed` isn't a valid bcrypt string — treat as a failed verify
        # rather than letting it bubble up as a 500.
        return False
