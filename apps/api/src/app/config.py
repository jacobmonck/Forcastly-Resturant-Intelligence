from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: Literal["development", "staging", "production", "test"] = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "change-me"

    # Waitlist: salt for SHA-256-hashing the visitor IP before persisting.
    # Treat it like SECRET_KEY — staging/prod must override the default at
    # startup (see app.main).
    waitlist_ip_salt: str = "change-me-waitlist-salt"

    # CORS — comma-separated list of origins allowed to call the API. The
    # Next.js dashboard reads NEXT_PUBLIC_API_BASE_URL and runs on a different
    # origin, so the API must explicitly allow it.
    cors_allow_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Disables the auth/invite rate limiters when True. Intended for E2E
    # tests, where a single test machine generates many login attempts
    # from one IP and would otherwise trip the per-IP cap. Never set this
    # in production — the limiter is a meaningful brute-force backstop.
    rate_limit_disabled: bool = False

    # Database
    database_url: str = (
        "postgresql+psycopg://restaurant:restaurant@localhost:5432/restaurant_intelligence"
    )

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Logging
    log_level: str = "INFO"

    # Forecasting
    chronos_model_id: str = "amazon/chronos-2"
    chronos_device: str = "auto"
    forecast_engine: Literal["chronos", "lightgbm", "test_mock"] = "chronos"
    forecast_model_cache_dir: str = "/app/.cache/huggingface"
    forecast_batch_size: int = 64
    default_forecast_horizon_days: int = 7
    max_forecast_horizon_days: int = 30
    min_history_days: int = 30
    max_bulk_observations_per_request: int = 50000

    # Object storage. SeaweedFS in dev (S3-compatible), drop-in for real AWS S3
    # in prod by overriding S3_ENDPOINT_URL to "" (empty falls back to AWS).
    s3_endpoint_url: str | None = "http://seaweedfs:8333"
    s3_region: str = "us-east-1"
    # SeaweedFS in dev runs without auth — boto3 still requires non-empty
    # access/secret strings, hence the placeholder defaults. Override in prod.
    s3_access_key: str = "seaweed-dev-access"
    s3_secret_key: str = "seaweed-dev-secret"
    s3_bucket_models: str = "restaurant-models"
    # Trained-model storage layout under s3_bucket_models:
    #   {model_kind}/{business_id}/{version}.{ext}
    # e.g. lightgbm/8f65bec1.../{uuid}.pkl
    #      chronos_lora/8f65bec1.../{uuid}/adapter_model.bin  (future)

    # Weather
    open_meteo_base_url: str = "https://api.open-meteo.com"
    open_meteo_timeout_seconds: int = 30

    # Email
    email_provider: Literal["resend", "postmark", "fake"] = "fake"
    resend_api_key: str = ""
    postmark_api_key: str = ""

    # Square POS
    square_environment: Literal["sandbox", "production"] = "sandbox"
    square_access_token: str = ""

    @field_validator("forecast_engine", mode="before")
    @classmethod
    def validate_engine(cls, v: str) -> str:
        return v.lower().strip()

    @property
    def is_testing(self) -> bool:
        return self.app_env == "test"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.cors_allow_origins.strip()
        if not raw:
            return []
        if raw == "*":
            return ["*"]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
