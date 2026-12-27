import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests (D30) for the admin portal, through the real Keycloak sign-in and the real services.
 *
 * Needs the local stack (infra/compose) and Keycloak's development realm, whose test accounts they use.
 * The portal is started with `pnpm dev` (or reused if it is already running) unless ADMIN_URL points at one.
 *
 *     pnpm --filter @bodyscript/admin e2e
 */
const baseURL = process.env.ADMIN_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./e2e",
  outputDir: "./e2e/.results",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never", outputFolder: "e2e/.report" }]] : "list",
  // the full Chromium in its new headless mode, the same browser people use
  use: { baseURL, channel: "chromium", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "sign-in", testMatch: /auth\.setup\.ts/ },
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], storageState: "e2e/.auth/admin.json" },
      dependencies: ["sign-in"],
    },
    {
      name: "phone",
      use: { ...devices["Pixel 7"], storageState: "e2e/.auth/admin.json" },
      dependencies: ["sign-in"],
      testMatch: /navigation\.spec\.ts/,
    },
  ],
  // With ADMIN_URL set (CI, another test environment) the portal is already running there.
  webServer: process.env.ADMIN_URL
    ? undefined
    : { command: "pnpm dev", url: `${baseURL}/signin`, reuseExistingServer: true, timeout: 120_000 },
});
