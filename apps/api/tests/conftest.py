from __future__ import annotations

import os
import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("FORECAST_ENGINE", "test_mock")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("EMAIL_PROVIDER", "fake")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("WAITLIST_IP_SALT", "test-salt-do-not-use-in-prod")

from app.database import Base, get_db
from app.dependencies import get_current_user, require_business_access
from app.main import create_app
from app.modules.users.models import User
from app.shared.security import hash_password


@pytest.fixture(scope="session")
def engine():
    _engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(_engine)
    return _engine


@pytest.fixture(scope="session")
def session_factory(engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db(engine, session_factory) -> Generator[Session, None, None]:
    connection = engine.connect()
    transaction = connection.begin()
    session = session_factory(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def test_user(db) -> User:
    """A persistent superuser used as the authenticated principal in tests.

    Marked ``is_superuser=True`` so ``require_business_access`` skips the
    membership check — individual tests can still exercise membership
    logic explicitly by inserting their own user + membership rows.
    """
    user = User(
        id=uuid.uuid4(),
        email="tests@example.com",
        hashed_password=hash_password("test-password"),
        full_name="Test User",
        is_active=True,
        is_superuser=True,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def app(db, test_user):
    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    # Skip real JWT decoding in tests. Auth and per-business access checks
    # both resolve to the fixture user — production code paths still run,
    # but the bearer-token plumbing is replaced with a direct user object
    # so tests don't need to mint and pass JWTs on every request.
    application.dependency_overrides[get_current_user] = lambda: test_user
    application.dependency_overrides[require_business_access] = lambda: test_user
    return application


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=True)


@pytest.fixture
def business_id(db) -> uuid.UUID:
    from app.modules.businesses.models import Business

    bid = uuid.uuid4()
    b = Business(
        id=bid,
        name="Test Restaurant",
        slug=f"test-restaurant-{bid.hex[:6]}",
        timezone="UTC",
    )
    db.add(b)
    db.flush()
    return bid


@pytest.fixture
def location_id(db, business_id) -> uuid.UUID:
    from app.modules.locations.models import Location

    lid = uuid.uuid4()
    loc = Location(
        id=lid,
        business_id=business_id,
        name="Main Street",
        country="US",
        timezone="UTC",
        latitude=40.7128,
        longitude=-74.0060,
    )
    db.add(loc)
    db.flush()
    return lid


@pytest.fixture
def item_id(db, business_id) -> uuid.UUID:
    from app.modules.items.models import Item

    iid = uuid.uuid4()
    item = Item(
        id=iid,
        business_id=business_id,
        name="Burger",
        unit="each",
        is_forecastable=True,
    )
    db.add(item)
    db.flush()
    return iid
