/**
 * Backend error shape:
 *
 *   { "error": { "code": "...", "message": "...", "details": {} } }
 *
 * `ApiError` wraps that into a typed exception the UI can match on.
 */

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: Record<string, unknown>;

  constructor(message: string, code: string, status: number, details: Record<string, unknown> = {}) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export function isApiError(err: unknown): err is ApiError {
  return err instanceof ApiError;
}

/**
 * Try to parse the backend error envelope. Falls back to a generic
 * message for empty/unexpected bodies so the UI never has to render
 * raw stack traces.
 */
export function parseApiError(status: number, body: unknown): ApiError {
  if (body && typeof body === "object" && "error" in body) {
    const envelope = (body as ApiErrorBody).error;
    if (envelope && typeof envelope.message === "string") {
      return new ApiError(
        envelope.message,
        envelope.code ?? "unknown_error",
        status,
        (envelope.details as Record<string, unknown>) ?? {},
      );
    }
  }
  if (status === 0) return new ApiError("Could not reach the server.", "network_error", 0);
  if (status === 401) return new ApiError("You are not signed in.", "unauthorized", 401);
  if (status === 403) return new ApiError("You don't have access to this resource.", "forbidden", 403);
  if (status === 404) return new ApiError("Not found.", "not_found", 404);
  return new ApiError(`Request failed (${status}).`, "unknown_error", status);
}
