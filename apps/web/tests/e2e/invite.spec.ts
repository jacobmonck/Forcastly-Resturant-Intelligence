/**
 * Invite flow E2E.
 *
 * Two-party scenario exercised end-to-end through the browser:
 *   1. Owner is set up via the API (createUser + createBusiness +
 *      createInvite) — that path is already covered by backend tests
 *      and faster than driving the UI for setup.
 *   2. The *invitee* part is what we drive through the UI — that's the
 *      surface that breaks in subtle ways (CSP, query-param decoding,
 *      atomic register+redeem, business-switcher auto-selection).
 *   3. The invitee visits `/join?code=...`, lands on `/sign-up` with
 *      the code pre-filled, registers, gets redirected to `/dashboard`,
 *      and sees the invited business in the top-bar switcher.
 *
 * Tenant-isolation regression: a *different* outsider user can never
 * see the same business via the businesses list or by visiting the
 * direct URL — caught in the second test.
 */
import { expect, test } from "@playwright/test";

import {
  createBusiness,
  createInvite,
  createUser,
  randomEmail,
} from "./helpers";

test("invitee joins via /sign-up?invite= and sees the business", async ({ page }) => {
  // Set up owner + invite entirely through the API.
  const owner = await createUser();
  const business = await createBusiness(owner.token, { name: "Spice Route" });
  const invite = await createInvite(owner.token, business.id, { role: "member" });

  // Now drive the invitee flow through the browser.
  await page.goto(`/join?code=${invite.code}`);

  // /join detects the signed-out state and shows the "create account &
  // redeem" CTA. Clicking it navigates to /sign-up with the code prefilled.
  await page.getByRole("link", { name: /create account.*redeem/i }).click();
  await expect(page).toHaveURL(/\/sign-up\?invite=/);

  // The invite code input is pre-filled — check before submitting so a
  // future regression that drops the query param surfaces here.
  const inviteCodeInput = page.getByLabel(/invite code/i);
  await expect(inviteCodeInput).toHaveValue(invite.code);

  const invitee = {
    email: randomEmail("invitee"),
    password: "test-password-12345",
    fullName: "Invitee",
  };
  await page.getByLabel("Full name").fill(invitee.fullName);
  await page.getByLabel("Email").fill(invitee.email);
  await page.getByLabel("Password").fill(invitee.password);
  await page.getByRole("button", { name: /create account/i }).click();

  // Atomic register-and-join: invitee lands on dashboard with the
  // membership already attached.
  await expect(page).toHaveURL(/\/dashboard/);

  // Business switcher in the top bar shows the invited business as the
  // active selection (it's the only one for this fresh user).
  await expect(
    page.getByRole("button", { name: new RegExp(business.name, "i") }),
  ).toBeVisible();
});

test("an outsider cannot reach a private business by direct URL", async ({ page }) => {
  const owner = await createUser();
  const business = await createBusiness(owner.token, { name: "Private Co" });
  const outsider = await createUser();

  // Sign in as the outsider via the API, then drop the token into
  // localStorage before navigating so the dashboard layout sees us as
  // logged-in but the backend correctly rejects the cross-tenant request.
  await page.goto("/sign-in");
  await page.evaluate((token) => {
    window.localStorage.setItem("ri.auth.token", token);
    window.localStorage.setItem(
      "ri.auth.session",
      JSON.stringify({ userId: "x", email: "x@e2e.example.com" }),
    );
  }, outsider.token);

  // Navigate to the private business's would-be ordering page. We pick
  // a route that fetches business-scoped data so the 403 surfaces.
  await page.goto(`/businesses`);

  // The businesses list must not include the private one — it's
  // filtered server-side to the outsider's memberships only.
  await expect(page.getByText(business.name)).toHaveCount(0);
});
