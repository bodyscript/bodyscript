import { expect, type Page } from "@playwright/test";

/**
 * Test accounts from infra/compose/keycloak/bodyscript-realm.json (development realm only; see infra/README.md).
 * Point E2E_ADMIN_* / E2E_USER_* elsewhere to run against another test environment.
 */
export const ADMIN = {
  username: process.env.E2E_ADMIN_USERNAME ?? "admin@bodyscript.local",
  password: process.env.E2E_ADMIN_PASSWORD ?? "admin-password-local",
};
export const USER = {
  username: process.env.E2E_USER_USERNAME ?? "demo@bodyscript.local",
  password: process.env.E2E_USER_PASSWORD ?? "demo-password-local",
};

/** From the portal's sign-in page through Keycloak's themed form and back. */
export async function signIn(page: Page, account: { username: string; password: string }) {
  await page.goto("/signin");
  await page.getByRole("button", { name: "Continue to sign in" }).click();
  await expect(page.locator("#kc-form-login")).toBeVisible();
  await page.locator("#username").fill(account.username);
  await page.locator("#password").fill(account.password);
  await page.locator("#kc-login").click();
}
