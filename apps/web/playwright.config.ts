import { defineConfig, devices } from "@playwright/test";

const PORT = 3000;
const BASE_URL = process.env.PLAYWRIGHT_BASE_URL ?? `http://localhost:${PORT}`;

export default defineConfig({
  testDir: "./tests/e2e",
  // Global setup blocks the run until the backend is healthy so the first
  // test failure isn't "request timeout" with no signal that the stack
  // isn't up.
  globalSetup: "./tests/e2e/global-setup.ts",
  // Files run in parallel — each test creates its own user via the API
  // helpers so there's no shared state to corrupt. ``workers`` defaults
  // to 1 locally because the docker-compose web container runs
  // ``next dev``, and Next.js dev mode compiles each route on first
  // hit; parallel cold compiles thrash the bundler and trip the expect
  // timeout. CI runs a production build, so override with
  // ``PLAYWRIGHT_WORKERS=4`` in the CI workflow.
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 1,
  workers: process.env.PLAYWRIGHT_WORKERS
    ? Number(process.env.PLAYWRIGHT_WORKERS)
    : 1,
  reporter: process.env.CI ? "github" : "list",
  // Dev-mode Next.js recompiles a route the first time it's hit per
  // server lifecycle, which can take 4–7 seconds on a cold container.
  // The default 5s expect timeout fires before the redirect lands.
  // Bumping the timeout here keeps assertions fast on warm runs (they
  // still resolve on the first poll) while giving cold runs room to
  // breathe. ``timeout`` controls the per-test budget; ``expect``
  // controls per-assertion polling.
  timeout: 60_000,
  expect: {
    timeout: 15_000,
  },
  use: {
    baseURL: BASE_URL,
    // Capture a trace on first retry so a CI flake is debuggable via
    // `pnpm exec playwright show-report` without having to reproduce.
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    navigationTimeout: 30_000,
    actionTimeout: 15_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  // When running locally the docker-compose web container is already
  // serving on :3000 — set ``PLAYWRIGHT_SKIP_WEBSERVER=1`` to use it
  // instead of booting another ``pnpm dev`` process. Default behavior
  // (boot our own) matches CI where the container may not be running.
  webServer: process.env.PLAYWRIGHT_SKIP_WEBSERVER
    ? undefined
    : {
        command: "pnpm dev",
        url: BASE_URL,
        timeout: 120_000,
        reuseExistingServer: !process.env.CI,
      },
});
