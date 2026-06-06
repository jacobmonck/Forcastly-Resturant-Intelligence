from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application error."""

    http_status: int = 500
    error_code: str = "internal_error"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(AppError):
    http_status = 404
    error_code = "not_found"


class ValidationError(AppError):
    http_status = 422
    error_code = "validation_error"


class ConflictError(AppError):
    http_status = 409
    error_code = "conflict"


class ForbiddenError(AppError):
    http_status = 403
    error_code = "forbidden"


class UnauthorizedError(AppError):
    http_status = 401
    error_code = "unauthorized"


class RateLimitedError(AppError):
    http_status = 429
    error_code = "rate_limited"


class ExternalServiceError(AppError):
    http_status = 502
    error_code = "external_service_error"


class ForecastError(AppError):
    http_status = 500
    error_code = "forecast_error"


class InsufficientDataError(AppError):
    http_status = 422
    error_code = "insufficient_data"


class MissingCovariateError(AppError):
    http_status = 422
    error_code = "missing_required_covariate"
