import { expect, test } from "@playwright/test";

// Runs on a desktop and a phone screen: every section is reachable from the navigation.
const SECTIONS = [
  { link: "Scans", heading: "Scans" },
  { link: "Exercises", heading: "Exercise catalog" },
  { link: "Users", heading: "Users" },
  { link: "Overview", heading: "Overview" },
];

test("every section is reachable from the navigation", async ({ page }) => {
  await page.goto("/");
  for (const { link, heading } of SECTIONS) {
    await page.getByRole("navigation", { name: "Sections" }).getByRole("link", { name: link, exact: true }).click();
    await expect(page.getByRole("heading", { name: heading, level: 1 })).toBeVisible();
  }
});

test("signing out ends the portal session", async ({ browser }) => {
  // its own copy of the session, so signing out here doesn't sign the other tests out
  const context = await browser.newContext({ storageState: "e2e/.auth/admin.json" });
  const page = await context.newPage();
  await page.goto("/");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/signin/);
  await page.goto("/users");
  await expect(page).toHaveURL(/\/signin\?.*callbackUrl=/);
  await context.close();
});
