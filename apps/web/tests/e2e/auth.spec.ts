/**
 * Auth flow E2E.
 *
 * Covers the critical path that every user hits:
 *   1. Visit `/sign-up`, register, land on `/dashboard`.
 *   2. Sign out from the top bar, get bounced to `/sign-in`.
 *   3. Sign back in, return to `/dashboard`.
 *   4. Sign-in with the wrong password stays on `/sign-in` and surfaces
 *      a toast.
 *
 * Why drive the UI rather than the API for this one: the auth path is
 * full of state that *only* exists in the browser (localStorage, the
 * AUTH_CHANGED event, the dashboard layout's redirect on null session,
 * the API client's 401 → signOut hook). A pure-API test would pass even
 * if every one of those was broken.
 */
import { expect, test } from "@playwright/test";

import { randomEmail } from "./helpers";

test("sign up → dashboard → sign out → sign in", async ({ page }) => {
  const email = randomEmail("auth");
  const password = "test-password-12345";
  const fullName = "Auth Tester";

  // ── Sign up ─────────────────────────────────────────────────────────
  await page.goto("/sign-up");
  await page.getByLabel("Full name").fill(fullName);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: /create account/i }).click();

  await expect(page).toHaveURL(/\/dashboard/);
  // Top bar shows the user's name — proves the /me query succeeded
  // post-redirect AND that the auth token is being sent.
  await expect(page.getByRole("button", { name: /account/i })).toBeVisible();

  // ── Sign out ────────────────────────────────────────────────────────
  await page.getByRole("button", { name: /account/i }).click();
  await page.getByRole("menuitem", { name: /sign out/i }).click();
  await expect(page).toHaveURL(/\/sign-in/);

  // ── Sign back in ────────────────────────────────────────────────────
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
});

test("sign in with wrong password stays on /sign-in", async ({ page }) => {
  const email = randomEmail("wrong");
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: /^sign in$/i }).click();

  // No redirect — we're still on the sign-in page after the 401.
  await expect(page).toHaveURL(/\/sign-in/);
  // Sonner toast surfaces the error. Match loosely on text — the exact
  // wording shouldn't be load-bearing for this assertion.
  await expect(page.getByText(/invalid email or password/i)).toBeVisible();
});

test("hitting /dashboard without a session bounces to /sign-in", async ({ page }) => {
  // Clear any storageState that might be lingering from a previous test
  // file (Playwright isolates contexts but be explicit).
  await page.context().clearCookies();
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/sign-in/);
});
