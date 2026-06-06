"""Cross-database column types that work with both PostgreSQL (production) and SQLite (tests)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import JSON, String, types
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


class FlexibleJSON(types.TypeDecorator):
    """JSONB on PostgreSQL, JSON on other databases (SQLite for tests)."""

    impl = types.JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(JSON())


class FlexibleUUID(types.TypeDecorator):
    """UUID on PostgreSQL, String(36) on other databases (SQLite for tests)."""

    impl = types.String
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(String(36))

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        return str(value)

    def process_result_value(self, value: Any, dialect: Any) -> uuid.UUID | None:
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))
