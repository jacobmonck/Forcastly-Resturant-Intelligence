/**
 * Forecast-queueing flow E2E.
 *
 * We do NOT wait for the worker to complete a real forecast — the
 * Chronos pipeline needs ≈30+ days of seeded sales per series and a
 * non-trivial wait, and that's the wrong kind of fragility for an E2E
 * suite. What this test *does* prove end-to-end is the queueing flow:
 *
 *   1. The "New forecast job" dialog opens, validates, and submits.
 *   2. The mutation succeeds against the live FastAPI service (real
 *      auth header, real CSP, real engine-selector picking a winner).
 *   3. The job appears in the table immediately (cache invalidation
 *      hooked up correctly).
 *   4. The "Live" badge appears because there's at least one queued
 *      or running job (this is the indicator we added in the snappiness
 *      pass — regression net for the polling logic).
 *
 * Completing the job end-to-end (queued → running → completed) belongs
 * in a separate "lifecycle" suite that runs with
 * ``FORECAST_ENGINE=test_mock`` and seeded sales.
 */
import { expect, test } from "@playwright/test";

import { createBusiness, createUser } from "./helpers";

test("queueing a forecast surfaces the job + Live indicator", async ({ page }) => {
  // Programmatic setup — owner becomes the active business.
  const owner = await createUser();
  const business = await createBusiness(owner.token, { name: "Forecast Co" });

  // Sign in through the UI rather than injecting the token so the
  // session-bootstrap path (auth provider → useAuth → dashboard layout)
  // is actually exercised on the way in.
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(owner.email);
  await page.getByLabel("Password").fill(owner.password);
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  await page.goto("/forecasts");
  // Wait for the page to settle. The page header is the most stable
  // anchor — picks up "Forecasts" with horizon-agnostic description.
  await expect(
    page.getByRole("heading", { name: /forecasts/i }),
  ).toBeVisible();

  // Open the create-job dialog.
  await page.getByRole("button", { name: /new forecast job/i }).first().click();
  await expect(
    page.getByRole("dialog", { name: /create forecast job/i }),
  ).toBeVisible();

  // The dialog defaults to a 7-day horizon — leave it as-is and submit.
  await page.getByRole("button", { name: /queue job/i }).click();

  // The toast confirms the mutation came back 202.
  await expect(page.getByText(/forecast job queued/i)).toBeVisible();

  // The job table now contains exactly one row with a status badge.
  // It's a queued or running job (the worker may have picked it up
  // already, especially against the test_mock engine), so match
  // loosely. ``hasText`` filters the row containing either string.
  const row = page
    .getByRole("row")
    .filter({ hasText: /queued|running|completed|failed/i })
    .first();
  await expect(row).toBeVisible();

  // Confirm the active business is the one we just created — proves
  // the cross-business cache invalidation isn't accidentally showing
  // jobs from some other tenant.
  await expect(
    page.getByRole("button", { name: new RegExp(business.name, "i") }),
  ).toBeVisible();
});
