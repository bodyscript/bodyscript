import { expect, test } from "@playwright/test";

import { signIn, USER } from "./helpers";

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("a portal page sends you to sign in, then back to it", async ({ page }) => {
    await page.goto("/users?q=demo");
    await expect(page).toHaveURL(/\/signin\?/);
    expect(new URL(page.url()).searchParams.get("callbackUrl")).toMatch(/\/users\?q=demo$/);
    await expect(page.getByRole("button", { name: "Continue to sign in" })).toBeVisible();
  });

  test("an app user without the admin role is turned away", async ({ page }) => {
    await signIn(page, USER);
    await expect(page).toHaveURL(/\/signin\?error=/);
    await expect(page.getByRole("alert").filter({ hasText: "not the admin portal" })).toBeVisible();
  });

  test("the BFF answers nothing without a session", async ({ request }) => {
    const response = await request.get("/api/auth/session");
    expect(await response.json()).toBeNull();
  });
});
