/**
 * Landing page E2E.
 *
 * Verifies the public marketing surface at `/`:
 *   1. Cold visit renders all sections.
 *   2. Submitting the hero waitlist form shows the success state inline.
 *   3. Submitting the final-CTA waitlist form shows the success state inline.
 *   4. Duplicate emails still see the success copy (the UI cannot leak
 *      whether the address was new).
 *   5. An authenticated user sees "Go to app" in the nav and clicking
 *      lands them on /dashboard.
 *   6. Hero form is submittable via keyboard.
 *
 * The waitlist POST is hit live against the API; `RATE_LIMIT_DISABLED=1`
 * is already set in the E2E env (per docs/e2e-testing.md), so a single
 * machine running the suite doesn't trip the per-IP cap.
 */
import { expect, test } from "@playwright/test";

import { randomEmail } from "./helpers";

test("logged-out visitor sees all landing sections", async ({ page }) => {
  await page.goto("/");

  // Nav
  await expect(page.getByRole("link", { name: /sign in/i })).toBeVisible();
  await expect(page.getByRole("link", { name: /join waitlist/i })).toBeVisible();

  // Hero
  await expect(
    page.getByRole("heading", { name: /forecasts your line cooks can trust/i }),
  ).toBeVisible();

  // Anchor sections — each is in the DOM by id.
  await expect(page.locator("#features")).toBeVisible();
  await expect(page.locator("#how-it-works")).toBeVisible();
  await expect(page.locator("#faq")).toBeVisible();

  // Footer
  await expect(page.getByText(/© 2026 Restaurant Intelligence/)).toBeVisible();
});

test("submitting the hero waitlist form shows success inline", async ({ page }) => {
  await page.goto("/");

  const email = randomEmail("hero-wl");
  // The hero section anchors to #waitlist; its form is the first on the page.
  const heroForm = page.locator("section#waitlist form").first();
  await heroForm.getByLabel(/email/i).fill(email);
  await heroForm.getByRole("button", { name: /join waitlist/i }).click();

  await expect(page.getByText(/you're on the list/i).first()).toBeVisible();
});

test("submitting the final-CTA waitlist form shows success inline", async ({ page }) => {
  await page.goto("/");

  const email = randomEmail("final-wl");
  // The final CTA holds the heading "Get on the list."; scope the form to its section.
  const finalCtaHeading = page.getByRole("heading", { name: /get on the list/i });
  await finalCtaHeading.scrollIntoViewIfNeeded();
  const finalForm = page
    .locator("section")
    .filter({ hasText: /get on the list/i })
    .locator("form");
  await finalForm.getByLabel(/email/i).fill(email);
  await finalForm.getByRole("button", { name: /join waitlist/i }).click();

  await expect(page.getByText(/you're on the list/i)).toBeVisible();
});

test("duplicate email submission still shows success copy", async ({ page }) => {
  const email = randomEmail("dup-wl");

  // First submission.
  await page.goto("/");
  const heroForm = page.locator("section#waitlist form").first();
  await heroForm.getByLabel(/email/i).fill(email);
  await heroForm.getByRole("button", { name: /join waitlist/i }).click();
  await expect(page.getByText(/you're on the list/i)).toBeVisible();

  // Fresh page load, same email.
  await page.goto("/");
  const heroForm2 = page.locator("section#waitlist form").first();
  await heroForm2.getByLabel(/email/i).fill(email);
  await heroForm2.getByRole("button", { name: /join waitlist/i }).click();
  // Identical success UI — the duplicate branch must not leak.
  await expect(page.getByText(/you're on the list/i)).toBeVisible();
});

test("authenticated user sees 'Go to app' in nav and it routes to /dashboard", async ({ page }) => {
  const email = randomEmail("landing-auth");
  const password = "test-password-12345";
  const fullName = "Landing Auth";

  // Sign up via UI (no API helper exists for this). Pattern mirrors auth.spec.ts.
  await page.goto("/sign-up");
  await page.getByLabel("Full name").fill(fullName);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: /create account/i }).click();

  // Sign-up lands on /dashboard.
  await expect(page).toHaveURL(/\/dashboard/);

  // Navigate back to / — should now show the authed nav.
  await page.goto("/");

  const goToApp = page.getByRole("link", { name: /go to app/i });
  await expect(goToApp).toBeVisible();
  await expect(page.getByRole("link", { name: /^sign in$/i })).toHaveCount(0);
  await goToApp.click();
  await expect(page).toHaveURL(/\/dashboard/);
});

test("hero waitlist form is keyboard-submittable", async ({ page }) => {
  await page.goto("/");

  const heroForm = page.locator("section#waitlist form").first();
  const emailInput = heroForm.getByLabel(/email/i);
  await emailInput.focus();
  await page.keyboard.type(randomEmail("kbd"));
  // Enter inside the input must submit the form — no mouse used.
  await page.keyboard.press("Enter");

  await expect(page.getByText(/you're on the list/i).first()).toBeVisible();
});
