import { expect, test } from "@playwright/test";

import { ADMIN, USER } from "./helpers";

// Read-only on purpose: these run against shared test data, so nothing is saved, disabled or sent.

test("the overview shows the pipeline and the people summary", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  const steps = page.getByRole("list", { name: "Steps a scan goes through" }).getByRole("listitem");
  await expect(steps).toHaveCount(7);
  await expect(page.locator("section[aria-labelledby='people-title']")).toBeVisible();
});

test("users can be searched by email", async ({ page }) => {
  await page.goto("/users");
  await page.getByPlaceholder("Search by name or email").fill("demo@");
  await page.getByPlaceholder("Search by name or email").press("Enter");
  await expect(page).toHaveURL(/q=demo/);
  await expect(page.getByRole("cell", { name: USER.username })).toBeVisible();
  await expect(page.getByRole("cell", { name: ADMIN.username })).toHaveCount(0);
});

test("an admin can't disable their own account", async ({ page }) => {
  await page.goto(`/users?q=${encodeURIComponent(ADMIN.username)}`);
  await page.getByRole("button", { name: /^Actions for / }).first().click();
  await expect(page.getByRole("menuitem", { name: "You can't disable yourself" })).toBeDisabled();
  await page.keyboard.press("Escape");
});

test("scans can be filtered by status", async ({ page }) => {
  await page.goto("/scans");
  await expect(page.getByRole("heading", { name: "Scans", level: 1 })).toBeVisible();
  const filters = page.getByRole("navigation", { name: "Filter by status" });
  await filters.getByRole("link").nth(1).click();
  await expect(page).toHaveURL(/status=/);
});

test("the exercise editor opens with the exercise's details", async ({ page }) => {
  await page.goto("/exercises");
  await expect(page.getByRole("heading", { name: "Exercise catalog", level: 1 })).toBeVisible();
  const edit = page.getByRole("button", { name: /^Edit / }).first();
  const name = (await edit.getAttribute("aria-label"))!.replace(/^Edit /, "");
  await edit.click();
  const sheet = page.getByRole("dialog");
  await expect(sheet).toContainText(name);
  await expect(sheet.getByRole("button", { name: "Save changes" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
});
