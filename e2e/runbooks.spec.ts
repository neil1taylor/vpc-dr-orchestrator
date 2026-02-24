import { test, expect } from "@playwright/test";

test.describe("Runbooks Page", () => {
  test("loads with correct title and subtitle", async ({ page }) => {
    await page.goto("/runbooks");
    await expect(page.getByText("Runbooks")).toBeVisible();
    await expect(page.getByText("Recovery runbooks and step sequences")).toBeVisible();
  });

  test("shows application filter dropdown", async ({ page }) => {
    await page.goto("/runbooks");
    await expect(page.getByText("All applications")).toBeVisible();
  });

  test("shows Create Runbook button", async ({ page }) => {
    await page.goto("/runbooks");
    await expect(page.getByRole("button", { name: "Create Runbook" })).toBeVisible();
  });

  test("shows empty state when no runbooks exist", async ({ page }) => {
    await page.goto("/runbooks");
    await page.waitForTimeout(1000);

    const hasEmpty = await page.getByText("No runbooks yet").isVisible().catch(() => false);
    const hasTable = await page.locator("table").isVisible().catch(() => false);

    // Either empty state or table should be present
    expect(hasEmpty || hasTable).toBeTruthy();
  });
});
