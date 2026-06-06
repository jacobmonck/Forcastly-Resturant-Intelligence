/**
 * Central API client.
 *
 * All requests go through this module. Components MUST NOT call `fetch`
 * directly — use the feature hooks (features hooks.ts) which wrap
 * `apiFetch` in TanStack Query.
 *
 * Responsibilities:
 *
 *  - set the base URL from env
 *  - attach the auth token from the auth provider
 *  - parse the backend's `{ error: { code, message, details } }` shape
 *  - surface `ApiError` so the UI can match on `.code` and `.status`
 *  - support `AbortSignal` for request cancellation
 *
 * Two surfaces:
 *
 *  - `apiFetch` — string-path + JSON helper used by feature hooks today.
 *    Pairs with hand-written types in `src/types/api.ts`.
 *  - `apiClient` — typed `openapi-fetch` client driven by the generated
 *    schema. After `pnpm generate:api` populates `generated/schema.d.ts`,
 *    feature code can migrate to this to drop the hand-typed responses
 *    in favor of fully typed paths + bodies.
 */

import createOpenApiFetchClient from "openapi-fetch";

import { authProvider } from "@/lib/auth/provider";
import { env } from "@/lib/env";

import { ApiError, parseApiError } from "./errors";
import type { paths } from "./generated/schema";

/**
 * Typed openapi-fetch client. Empty until `pnpm generate:api` runs — kept
 * here so the migration path is one line per feature: replace `apiFetch`
 * calls with `apiClient.GET(...)`.
 *
 * The middleware below mirrors `apiFetch`'s behavior so a feature
 * migrating from one to the other doesn't silently lose auth or 401
 * handling. Without these hooks, code calling `apiClient.GET(...)` would
 * fire requests without an `Authorization` header and would leave a stale
 * session in place after the server invalidated it.
 */
export const apiClient = createOpenApiFetchClient<paths>({
  baseUrl: env.apiBaseUrl,
  headers: { Accept: "application/json" },
});

apiClient.use({
  async onRequest({ request }) {
    const token = await authProvider.getAccessToken();
    if (token) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
  async onResponse({ response }) {
    if (response.status === 401) void authProvider.signOut();
    return response;
  },
});

export interface ApiFetchOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | null | undefined>;
  signal?: AbortSignal;
  /** Override Accept (e.g. for CSV exports). */
  accept?: string;
}

function buildUrl(path: string, query: ApiFetchOptions["query"]): string {
  const url = `${env.apiBaseUrl}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === null || value === undefined) continue;
    params.set(key, String(value));
  }
  const qs = params.toString();
  return qs.length ? `${url}?${qs}` : url;
}

/**
 * The single entry point for HTTP calls. Returns typed JSON or throws
 * `ApiError`. Use it from feature `api.ts` modules; never from components.
 */
export async function apiFetch<T>(path: string, opts: ApiFetchOptions = {}): Promise<T> {
  const headers = new Headers({ Accept: opts.accept ?? "application/json" });
  if (opts.body !== undefined) headers.set("Content-Type", "application/json");
  const token = await authProvider.getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(buildUrl(path, opts.query), {
      method: opts.method ?? "GET",
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
    });
  } catch (err) {
    if ((err as { name?: string }).name === "AbortError") throw err;
    throw new ApiError("Could not reach the server.", "network_error", 0);
  }

  if (response.status === 204) return undefined as T;

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // backend returned non-JSON; fall through to the generic parser
    }
    if (response.status === 401) {
      // Session is bad — drop the local token so the dashboard layout
      // redirects to /sign-in on the next render. Awaiting signOut is
      // pointless here (it's synchronous storage work) but keeps the
      // event order predictable.
      void authProvider.signOut();
    }
    throw parseApiError(response.status, body);
  }

  return (await response.json()) as T;
}

/**
 * Raw `Response` for endpoints that return non-JSON (CSV exports, file
 * downloads). Same error handling and auth as `apiFetch`.
 */
export async function rawApiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = await authProvider.getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${env.apiBaseUrl}${path}`, { ...init, headers });
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // intentionally ignored
    }
    if (response.status === 401) void authProvider.signOut();
    throw parseApiError(response.status, body);
  }
  return response;
}
