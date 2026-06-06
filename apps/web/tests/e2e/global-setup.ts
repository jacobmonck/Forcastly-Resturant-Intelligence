/**
 * Runs once before any E2E test. Fails fast (and loudly) if the docker
 * stack isn't reachable, with a hint about how to start it — saves five
 * minutes of "why is every test timing out" debugging on a stale dev
 * environment.
 */
import { waitForApi } from "./helpers";

const WEB_BASE = process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000";

/**
 * Hit each route the suite touches once so Next.js dev mode finishes
 * its on-demand compile *before* the timed assertions start. Without
 * this, the first test under each route eats a 4–7s compile and trips
 * the expect timeout. Sequential fetches keep the container's dev
 * compiler from thrashing on parallel cold compiles.
 */
async function warmDevRoutes() {
  const routes = [
    "/sign-in",
    "/sign-up",
    "/dashboard",
    "/forecasts",
    "/team",
    "/businesses",
    "/join",
  ];
  for (const path of routes) {
    try {
      await fetch(`${WEB_BASE}${path}`, { redirect: "manual" });
    } catch {
      // Ignore — the web service might still be coming up. The per-test
      // navigations pay the compile cost then.
    }
  }
}

export default async function globalSetup() {
  console.log("[e2e] waiting for backend …");
  await waitForApi();
  console.log("[e2e] backend ready");

  console.log("[e2e] warming dev-mode routes …");
  await warmDevRoutes();
  console.log("[e2e] routes warm");

  if (process.env.RATE_LIMIT_DISABLED !== "true") {
    // Not strictly required (the limits are generous enough for ≈10
    // tests against unique emails) but flag the risk loudly so a flaky
    // suite isn't a mystery later.
    console.warn(
      "[e2e] WARNING: RATE_LIMIT_DISABLED is not set. If the suite " +
        "grows past ~10 logins per run, bring the stack up with " +
        "`RATE_LIMIT_DISABLED=true docker compose up -d --force-recreate api`.",
    );
  }
}
