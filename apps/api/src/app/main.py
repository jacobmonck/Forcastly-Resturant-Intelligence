from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Import all models to ensure they are registered with SQLAlchemy
import app.modules.businesses.models  # noqa: F401
import app.modules.email.models  # noqa: F401
import app.modules.forecasting.models  # noqa: F401
import app.modules.inventory.models  # noqa: F401
import app.modules.items.models  # noqa: F401
import app.modules.jobs.models  # noqa: F401
import app.modules.locations.models  # noqa: F401
import app.modules.members.models  # noqa: F401
import app.modules.notifications.models  # noqa: F401
import app.modules.ordering.models  # noqa: F401
import app.modules.pos_integrations.models  # noqa: F401
import app.modules.recipes.models  # noqa: F401
import app.modules.suppliers.models  # noqa: F401
import app.modules.users.models  # noqa: F401
import app.modules.waitlist.models  # noqa: F401
import app.modules.weather.models  # noqa: F401
from app.config import get_settings
from app.database import check_database_connection
from app.exceptions import AppError
from app.logging_config import configure_logging
from app.modules.jobs.queue import check_redis_connection
from app.shared.responses import app_error_handler, unhandled_error_handler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    # Fail fast if the JWT signing key wasn't overridden in a non-dev env —
    # the default ``change-me`` value is well-known and lets anyone who can
    # read this codebase forge a session for any user. ``test`` is allowed
    # so the suite can run with defaults; ``development`` is allowed so
    # ``docker compose up`` works for new contributors.
    if settings.app_env in ("staging", "production"):
        if settings.secret_key == "change-me":
            raise RuntimeError(
                "SECRET_KEY must be set to a long random value when "
                f"APP_ENV={settings.app_env!r}. Refusing to start with the "
                "default development key."
            )
        if settings.s3_secret_key == "seaweed-dev-secret":
            # The default S3 credential is committed in dev and would let
            # anyone reading the codebase exfiltrate persisted model
            # bundles in prod. Force the operator to set a real one.
            raise RuntimeError(
                "S3_SECRET_KEY must be set when APP_ENV="
                f"{settings.app_env!r}. Refusing to start with the default "
                "SeaweedFS dev credential."
            )
        if settings.waitlist_ip_salt == "change-me-waitlist-salt":
            raise RuntimeError(
                "WAITLIST_IP_SALT must be set when APP_ENV="
                f"{settings.app_env!r}. Refusing to start with the default "
                "development salt."
            )

    app = FastAPI(
        title="Restaurant Intelligence API",
        description="Multi-tenant restaurant forecasting and ordering intelligence platform",
        version="0.1.0",
        lifespan=lifespan,
    )

    cors_origins = settings.cors_origins_list
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials="*" not in cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["Content-Disposition"],
        )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    from fastapi import Depends

    from app.dependencies import require_business_access
    from app.modules.auth.router import router as auth_router
    from app.modules.businesses.router import router as business_router
    from app.modules.dashboard.router import router as dashboard_router
    from app.modules.email.router import router as email_router
    from app.modules.forecasting.router import router as forecast_router
    from app.modules.inventory.router import router as inventory_router
    from app.modules.items.router import router as item_router
    from app.modules.locations.router import router as location_router
    from app.modules.members.router import router as members_router
    from app.modules.notifications.router import router as notification_router
    from app.modules.ordering.router import router as ordering_router
    from app.modules.pos_integrations.router import router as pos_router
    from app.modules.recipes.router import router as recipe_router
    from app.modules.suppliers.router import router as supplier_router
    from app.modules.users.router import router as users_router
    from app.modules.weather.router import router as weather_router

    prefix = settings.api_v1_prefix

    # Auth endpoints are deliberately open — they're how a client *gets* a
    # session in the first place. Everything else is gated by
    # `require_business_access`, which validates the JWT and (when the path
    # contains `{business_id}`) checks the caller has membership.
    app.include_router(auth_router, prefix=prefix)

    from app.modules.waitlist.router import router as waitlist_router

    # Public — same reasoning as auth_router. The marketing page hits
    # this endpoint before the visitor has any session.
    app.include_router(waitlist_router, prefix=prefix)

    protected = [Depends(require_business_access)]
    app.include_router(business_router, prefix=prefix, dependencies=protected)
    app.include_router(location_router, prefix=prefix, dependencies=protected)
    app.include_router(item_router, prefix=prefix, dependencies=protected)
    app.include_router(forecast_router, prefix=prefix, dependencies=protected)
    app.include_router(weather_router, prefix=prefix, dependencies=protected)
    app.include_router(recipe_router, prefix=prefix, dependencies=protected)
    app.include_router(inventory_router, prefix=prefix, dependencies=protected)
    app.include_router(supplier_router, prefix=prefix, dependencies=protected)
    app.include_router(ordering_router, prefix=prefix, dependencies=protected)
    app.include_router(notification_router, prefix=prefix, dependencies=protected)
    app.include_router(pos_router, prefix=prefix, dependencies=protected)
    app.include_router(email_router, prefix=prefix, dependencies=protected)
    app.include_router(dashboard_router, prefix=prefix, dependencies=protected)
    app.include_router(users_router, prefix=prefix, dependencies=protected)
    app.include_router(members_router, prefix=prefix, dependencies=protected)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> JSONResponse:
        db_ok = check_database_connection()
        redis_ok = check_redis_connection()
        status = "ok" if db_ok and redis_ok else "degraded"
        code = 200 if status == "ok" else 503
        return JSONResponse(
            status_code=code,
            content={
                "status": status,
                "checks": {
                    "database": "ok" if db_ok else "error",
                    "redis": "ok" if redis_ok else "error",
                },
            },
        )

    return app


app = create_app()
