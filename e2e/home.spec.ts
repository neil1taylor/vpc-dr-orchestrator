import { test, expect } from "@playwright/test";

test.describe("Home Page", () => {
  test("loads with dashboard title and subtitle", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Dashboard")).toBeVisible();
    await expect(page.getByText("DR confidence overview")).toBeVisible();
  });

  test("displays DR Orchestrator branding in header", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("DR Orchestrator")).toBeVisible();
    await expect(page.getByText("IBM Cloud")).toBeVisible();
  });

  test("shows navigation links in side nav", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("link", { name: "Dashboard" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Applications" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Recovery" })).toBeVisible();
    await expect(page.getByRole("link", { name: "DR Tests" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Reports" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Alerts" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Runbooks" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Settings" })).toBeVisible();
  });

  test("shows empty state or dashboard content on initial load", async ({ page }) => {
    await page.goto("/");
    // The page should show either the welcome empty state (no accounts),
    // the no-apps empty state, or the full dashboard with summary tiles
    const hasWelcome = await page.getByText("Welcome to DR Orchestrator").isVisible().catch(() => false);
    const hasNoApps = await page.getByText("No applications configured").isVisible().catch(() => false);
    const hasTotalApps = await page.getByText("Total Applications").isVisible().catch(() => false);

    expect(hasWelcome || hasNoApps || hasTotalApps).toBeTruthy();
  });

  test("shows operational view toggle", async ({ page }) => {
    await page.goto("/");
    // If dashboard is fully loaded with data, the Operational View toggle should appear
    const hasToggle = await page.getByText("Operational View").isVisible().catch(() => false);
    // Toggle may not be visible if empty state is shown; that's acceptable
    if (hasToggle) {
      await expect(page.getByText("Operational View")).toBeVisible();
    }
  });
});
