import { expect, test as setup } from "@playwright/test";

import { ADMIN, signIn } from "./helpers";

setup("sign in as the admin test account", async ({ page }) => {
  await signIn(page, ADMIN);
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  await page.context().storageState({ path: "e2e/.auth/admin.json" });
});
