"""
Counter-based rate limiting for auth + invite endpoints.

Two backends:
* :class:`RedisBackend` — uses ``INCR`` + ``EXPIRE`` against the shared
  Redis instance so limits hold across api + worker processes.
* :class:`InMemoryBackend` — single-process dict for tests. Reset via
  :func:`_get_limiter().backend.reset()` in fixtures.

Both fail **open** on backend errors (logged at WARNING). Brute-force
slowness is one defence layer; we'd rather not take auth offline because
Redis blipped. The bcrypt cost on ``/auth/login`` already makes 1000s of
attempts/minute infeasible — the limiter exists to make the *practical*
bar much lower.

The limiter is configured per app_env so the test suite doesn't have to
think about it unless a test explicitly drives the limiter:

* ``test``        → InMemoryBackend, **disabled by default** (per-test
                    opt-in via the ``enable_rate_limit`` fixture).
* ``development`` → RedisBackend, enabled.
* ``staging``     → RedisBackend, enabled.
* ``production``  → RedisBackend, enabled.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from app.config import get_settings
from app.exceptions import RateLimitedError

logger = logging.getLogger(__name__)


class RateLimitBackend(Protocol):
    def consume(self, scope: str, key: str, limit: int, window_seconds: int) -> bool:
        """Return True if the request is within the limit, False if exceeded."""
        ...

    def reset(self) -> None:
        ...


class InMemoryBackend:
    """Process-local sliding-window counter. Suitable for tests + single-worker dev."""

    def __init__(self) -> None:
        # key → (count, window_expires_at_monotonic)
        self._counters: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def consume(self, scope: str, key: str, limit: int, window_seconds: int) -> bool:
        full_key = f"{scope}:{key}"
        now = time.monotonic()
        with self._lock:
            count, expires_at = self._counters.get(full_key, (0, 0.0))
            if now >= expires_at:
                count = 0
                expires_at = now + window_seconds
            count += 1
            self._counters[full_key] = (count, expires_at)
        return count <= limit

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()


class RedisBackend:
    """Atomic INCR + EXPIRE counter. Survives across api and worker processes."""

    def consume(self, scope: str, key: str, limit: int, window_seconds: int) -> bool:
        from app.modules.jobs.queue import get_redis_connection

        full_key = f"rl:{scope}:{key}"
        try:
            r = get_redis_connection()
            count = r.incr(full_key)
            if count == 1:
                # Only set TTL on first increment in the window — subsequent
                # INCRs in the same window keep the original TTL.
                r.expire(full_key, window_seconds)
            return int(count) <= limit
        except Exception as exc:  # noqa: BLE001
            # Fail open: prefer availability over a hard dependency on
            # Redis for the auth path. The warning makes the failure visible.
            logger.warning(
                "Rate-limit backend error (failing open): %s", exc, exc_info=False
            )
            return True

    def reset(self) -> None:
        # No-op in prod — Redis TTLs handle expiry. Provided to satisfy the
        # Protocol so tests can swap backends freely.
        pass


@dataclass
class RateLimiter:
    """Holds a backend and an enabled flag so tests can opt in or out."""

    backend: RateLimitBackend
    enabled: bool

    def consume(
        self, scope: str, key: str, limit: int, window_seconds: int
    ) -> bool:
        if not self.enabled:
            return True
        return self.backend.consume(scope, key, limit, window_seconds)

    def enforce(
        self,
        scope: str,
        key: str,
        limit: int,
        window_seconds: int,
        *,
        message: str | None = None,
    ) -> None:
        """Raise :class:`RateLimitedError` if the request exceeds the limit."""
        if self.consume(scope, key, limit, window_seconds):
            return
        raise RateLimitedError(
            message or "Too many requests. Slow down and try again shortly."
        )


@lru_cache
def _get_limiter() -> RateLimiter:
    settings = get_settings()
    if settings.app_env == "test":
        # In-memory + disabled-by-default. Tests that exercise the limiter
        # flip ``enabled`` to True via the dedicated fixture.
        return RateLimiter(backend=InMemoryBackend(), enabled=False)
    # ``RATE_LIMIT_DISABLED=true`` lets E2E suites drive the api at full
    # speed from a single IP without tripping the per-IP cap. Refuse to
    # honor the flag in production so a stray env-var doesn't undermine
    # the auth backstop.
    enabled = not (
        settings.rate_limit_disabled and settings.app_env != "production"
    )
    return RateLimiter(backend=RedisBackend(), enabled=enabled)


def get_limiter() -> RateLimiter:
    return _get_limiter()


def client_ip(request_client_host: str | None) -> str:
    """Resolve an IP-bucket key from ``request.client.host``.

    ``request.client`` is the immediate TCP peer. In production behind a
    reverse proxy this is the proxy itself unless we parse
    ``X-Forwarded-For``; that's deferred until we know the prod topology.
    For dev + tests the immediate peer is the real client.
    """
    return request_client_host or "unknown"
