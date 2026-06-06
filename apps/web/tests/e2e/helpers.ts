/**
 * Tiny HTTP client + factories for E2E tests.
 *
 * These talk to the FastAPI backend directly (no browser) so a test can
 * stand up a fresh user + business in milliseconds before driving the
 * real UI through Playwright. Going through the API rather than the UI
 * for setup keeps tests focused on the behavior they actually care about
 * — the auth flow doesn't have to register every other test's user.
 *
 * Per-test isolation: every helper that creates state uses
 * ``randomEmail()`` / ``randomSlug()`` so concurrent tests can't collide.
 */
import { randomUUID } from "node:crypto";

const API_BASE =
  process.env.E2E_API_BASE_URL ?? "http://localhost:8000/api/v1";

export interface ApiUser {
  email: string;
  password: string;
  token: string;
  userId: string;
}

export function randomEmail(prefix = "e2e"): string {
  // Use ``example.com`` rather than ``example.test`` — the backend's
  // ``EmailStr`` (via email-validator) rejects the IETF reserved-use
  // ``.test`` TLD. The subdomain keeps these out of any real inbox.
  return `${prefix}-${randomUUID().slice(0, 8)}@e2e.example.com`;
}

export function randomSlug(prefix = "e2e"): string {
  return `${prefix}-${randomUUID().slice(0, 8)}`;
}

async function apiPost<T>(
  path: string,
  body: unknown,
  token?: string,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  });
  const text = await res.text();
  if (!res.ok) {
    throw new Error(
      `POST ${path} failed: ${res.status} ${text.slice(0, 200)}`,
    );
  }
  return JSON.parse(text) as T;
}

async function apiGet<T>(path: string, token?: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      Accept: "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  const text = await res.text();
  if (!res.ok) {
    throw new Error(
      `GET ${path} failed: ${res.status} ${text.slice(0, 200)}`,
    );
  }
  return JSON.parse(text) as T;
}

interface AuthResponse {
  access_token: string;
  user: { id: string; email: string };
  memberships: unknown[];
}

/**
 * Register a fresh user via ``POST /auth/register`` and return the credentials
 * + the bearer token. Tests use this to skip the sign-up UI flow when they
 * really only care about post-auth behavior.
 */
export async function createUser(
  options: { email?: string; password?: string; fullName?: string } = {},
): Promise<ApiUser> {
  const email = options.email ?? randomEmail();
  const password = options.password ?? "test-password-12345";
  const data = await apiPost<AuthResponse>("/auth/register", {
    email,
    password,
    full_name: options.fullName ?? "E2E User",
  });
  return {
    email,
    password,
    token: data.access_token,
    userId: data.user.id,
  };
}

interface BusinessResponse {
  id: string;
  name: string;
  slug: string;
}

/** Create a business via ``POST /businesses``; the caller becomes its owner. */
export async function createBusiness(
  token: string,
  options: { name?: string; slug?: string } = {},
): Promise<BusinessResponse> {
  const slug = options.slug ?? randomSlug();
  return apiPost<BusinessResponse>(
    "/businesses",
    { name: options.name ?? "E2E Co", slug },
    token,
  );
}

interface InviteResponse {
  id: string;
  code: string;
  role: "owner" | "admin" | "member";
}

/** Mint an invite for ``businessId``; returns the plaintext code. */
export async function createInvite(
  token: string,
  businessId: string,
  options: { role?: "owner" | "admin" | "member"; max_uses?: number } = {},
): Promise<InviteResponse> {
  return apiPost<InviteResponse>(
    `/businesses/${businessId}/invites`,
    {
      role: options.role ?? "member",
      expires_in_days: 7,
      max_uses: options.max_uses ?? 1,
    },
    token,
  );
}

/** ``GET /me`` — read back the authed user + their membership snapshot. */
export async function getMe(
  token: string,
): Promise<{ user: { id: string; email: string }; memberships: Array<{ business_id: string; role: string }> }> {
  return apiGet("/me", token);
}

/**
 * Block until the API responds 200 on ``/health``. Used by global-setup
 * to fail fast with a clear message when the docker stack isn't up.
 */
export async function waitForApi(timeoutMs = 30_000): Promise<void> {
  const healthUrl = API_BASE.replace(/\/api\/v1$/, "") + "/health";
  const started = Date.now();
  let lastErr: unknown = null;
  while (Date.now() - started < timeoutMs) {
    try {
      const res = await fetch(healthUrl);
      if (res.ok) return;
      lastErr = new Error(`status ${res.status}`);
    } catch (err) {
      lastErr = err;
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(
    `API did not become ready at ${healthUrl} within ${timeoutMs}ms ` +
      `(last error: ${String(lastErr)}). Run: docker compose up -d`,
  );
}
