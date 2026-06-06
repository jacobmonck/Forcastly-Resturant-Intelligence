/**
 * Team-management flow E2E.
 *
 * Owner adds a member by email, promotes them, then removes them.
 * Exercises every write path on the team page in one round-trip:
 *
 *   - Add Member dialog → POST /members
 *   - Role select → PATCH /members/{id}
 *   - Remove button + window.confirm → DELETE /members/{id}
 *
 * The confirm dialog is handled by registering a Playwright dialog
 * handler before the click — ``window.confirm`` returns truthy without
 * blocking the run.
 */
import { expect, test } from "@playwright/test";

import { createBusiness, createUser } from "./helpers";

test("owner can add, promote, and remove a member", async ({ page }) => {
  // Two fresh users + a business the owner owns.
  const owner = await createUser({ fullName: "Owner User" });
  const business = await createBusiness(owner.token, { name: "Team Test Co" });
  const member = await createUser({ fullName: "Member User" });

  // Owner signs in via the UI.
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(owner.email);
  await page.getByLabel("Password").fill(owner.password);
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  // Make sure the owner's business is selected — a fresh user only has
  // one membership so the switcher auto-picks it, but assert anyway so
  // a future bug doesn't make this a heisenbug.
  await expect(
    page.getByRole("button", { name: new RegExp(business.name, "i") }),
  ).toBeVisible();

  await page.goto("/team");
  await expect(page.getByRole("heading", { name: /team/i })).toBeVisible();

  // ── Add member ──────────────────────────────────────────────────────
  await page.getByRole("button", { name: /^add member$/i }).click();
  const dialog = page.getByRole("dialog", { name: /add a member by email/i });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel("Email").fill(member.email);
  await dialog.getByRole("button", { name: /^add member$/i }).click();

  await expect(
    page.getByText(new RegExp(`added ${member.email}`, "i")),
  ).toBeVisible();

  // The member row is now in the list with role "Member". Scope to
  // ``ul li`` rather than just ``li`` — the Sonner toast renders as
  // ``<ol data-sonner-toaster><li>…</li></ol>`` and its "Added X" text
  // contains the email too, so a bare ``li`` matcher would pick both.
  const memberRow = page.locator("ul li", { hasText: member.email });
  await expect(memberRow).toBeVisible();
  await expect(memberRow.getByText(/^member$/i)).toBeVisible();

  // ── Promote to admin via the role <Select> on the row ───────────────
  await memberRow.getByRole("combobox").click();
  // Sonner toast + select option both contain text — be specific via
  // role to avoid picking the wrong "Admin" string.
  await page.getByRole("option", { name: /^admin$/i }).click();

  await expect(
    page.getByText(new RegExp(`updated ${member.email} to admin`, "i")),
  ).toBeVisible();
  // Role selector now reflects the new role.
  await expect(memberRow.getByRole("combobox")).toHaveText(/admin/i);

  // ── Remove the member. window.confirm needs a dialog handler. ───────
  page.once("dialog", (d) => d.accept());
  await memberRow.getByRole("button", { name: /remove member|leave business/i }).click();
  await expect(page.getByText(/member removed/i)).toBeVisible();

  // The member row is gone — only the owner remains.
  await expect(page.locator("ul li", { hasText: member.email })).toHaveCount(0);
  await expect(page.locator("ul li", { hasText: owner.email })).toBeVisible();
});
