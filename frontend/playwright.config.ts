import { defineConfig, devices } from "@playwright/test";

/**
 * Critical-flow tests against the local web app.
 * The Vite server must be on http://127.0.0.1:5173 and the API on port 8000.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
