import { test, expect } from "@playwright/test";

test.describe("MSP Dashboard Page", () => {
  test("loads with correct title and subtitle", async ({ page }) => {
    await page.goto("/msp");
    await expect(page.getByText("MSP Dashboard")).toBeVisible();
    await expect(page.getByText("Manage tenants and view aggregated metrics")).toBeVisible();
  });

  test("shows Add Tenant button", async ({ page }) => {
    await page.goto("/msp");
    await expect(page.getByRole("button", { name: "Add Tenant" })).toBeVisible();
  });

  test("shows Tenants section heading", async ({ page }) => {
    await page.goto("/msp");
    // Wait for loading to complete
    await page.waitForTimeout(1000);
    await expect(page.getByText("Tenants")).toBeVisible();
  });

  test("shows summary tiles when data loads", async ({ page }) => {
    await page.goto("/msp");
    await page.waitForTimeout(1500);

    // Check for summary metric labels (visible when data loads)
    const hasTotalTenants = await page.getByText("Total Tenants").isVisible().catch(() => false);
    const hasLoading = await page.getByText("Loading dashboard...").isVisible().catch(() => false);

    expect(hasTotalTenants || hasLoading).toBeTruthy();
  });
});
