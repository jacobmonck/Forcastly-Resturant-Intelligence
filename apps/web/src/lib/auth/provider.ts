/**
 * Auth provider.
 *
 * Talks to the FastAPI ``/auth/login`` and ``/auth/register`` endpoints,
 * stores the resulting bearer token + user snapshot in localStorage, and
 * exposes a single ``getAccessToken()`` the API client uses to attach the
 * ``Authorization: Bearer …`` header on every request.
 *
 * Storage uses two keys so a stray write to one doesn't desync the other:
 *   - ``ri.auth.token`` — the JWT itself (string)
 *   - ``ri.auth.session`` — JSON snapshot of the user used to render
 *     the top bar before the ``/me`` query lands.
 *
 * 401 handling lives in the API client — when any request returns 401 it
 * calls ``authProvider.signOut()`` and the dashboard layout's
 * ``useAuth()`` hook picks up the missing session and redirects to
 * ``/sign-in``. Keeping that logic out of this module avoids a cycle.
 */

const TOKEN_STORAGE_KEY = "ri.auth.token";
const SESSION_STORAGE_KEY = "ri.auth.session";
/** Dispatched on session change so `useAuth` rerenders without a storage event. */
export const AUTH_CHANGED_EVENT = "ri:auth-changed";

function emitAuthChanged(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(AUTH_CHANGED_EVENT));
}

import { env } from "@/lib/env";
import { ApiError, parseApiError } from "@/lib/api/errors";

export interface AuthSession {
  userId: string;
  email: string;
  displayName?: string;
}

interface UserPayload {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
}

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: UserPayload;
  memberships: unknown[];
}

export interface SignUpOptions {
  displayName?: string;
  inviteCode?: string;
}

export interface AuthProvider {
  getSession(): Promise<AuthSession | null>;
  getAccessToken(): Promise<string | null>;
  signIn(email: string, password: string): Promise<AuthSession>;
  signUp(email: string, password: string, options?: SignUpOptions): Promise<AuthSession>;
  signOut(): Promise<void>;
}

function readSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
    return null;
  }
}

function writeSession(session: AuthSession | null): void {
  if (typeof window === "undefined") return;
  if (session) {
    window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
  } else {
    window.localStorage.removeItem(SESSION_STORAGE_KEY);
  }
}

function readToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

function writeToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function sessionFromUser(user: UserPayload): AuthSession {
  return {
    userId: user.id,
    email: user.email,
    displayName: user.full_name ?? undefined,
  };
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Could not reach the server.", "network_error", 0);
  }

  if (!response.ok) {
    let parsed: unknown = null;
    try {
      parsed = await response.json();
    } catch {
      // intentionally swallow — fall through to parseApiError for a generic message
    }
    throw parseApiError(response.status, parsed);
  }
  return (await response.json()) as T;
}

class ApiAuthProvider implements AuthProvider {
  async getSession(): Promise<AuthSession | null> {
    // A token without a session snapshot still counts as authenticated —
    // the snapshot is purely a display optimization, and `/me` will
    // backfill the real user shortly after boot.
    const session = readSession();
    if (session) return session;
    const token = readToken();
    return token ? { userId: "", email: "" } : null;
  }

  async getAccessToken(): Promise<string | null> {
    return readToken();
  }

  async signIn(email: string, password: string): Promise<AuthSession> {
    const data = await postJson<TokenResponse>("/auth/login", { email, password });
    writeToken(data.access_token);
    const session = sessionFromUser(data.user);
    writeSession(session);
    emitAuthChanged();
    return session;
  }

  async signUp(
    email: string,
    password: string,
    options: SignUpOptions = {},
  ): Promise<AuthSession> {
    const data = await postJson<TokenResponse>("/auth/register", {
      email,
      password,
      full_name: options.displayName ?? null,
      invite_code: options.inviteCode ?? null,
    });
    writeToken(data.access_token);
    const session = sessionFromUser(data.user);
    writeSession(session);
    emitAuthChanged();
    return session;
  }

  async signOut(): Promise<void> {
    writeToken(null);
    writeSession(null);
    emitAuthChanged();
  }
}

function createAuthProvider(): AuthProvider {
  return new ApiAuthProvider();
}

export const authProvider: AuthProvider = createAuthProvider();
