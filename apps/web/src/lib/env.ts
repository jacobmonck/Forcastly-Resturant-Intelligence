/**
 * Public environment variables exposed to the browser bundle.
 *
 * Anything secret stays on the backend — these are all `NEXT_PUBLIC_*`.
 */
export const env = {
  apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1",
  openapiUrl: process.env.NEXT_PUBLIC_OPENAPI_URL ?? "http://localhost:8000/openapi.json",
  appEnv: (process.env.NEXT_PUBLIC_APP_ENV ?? "development") as
    | "development"
    | "staging"
    | "production",
} as const;

export const isProduction = env.appEnv === "production";
