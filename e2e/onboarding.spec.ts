import { test, expect } from "@playwright/test";

test.describe("Onboarding Flow", () => {
  test("applications page has Create Application button for new users", async ({ page }) => {
    await page.goto("/applications");
    await expect(page.getByRole("button", { name: "Create Application" })).toBeVisible();
  });

  test("home page empty state provides action to connect account", async ({ page }) => {
    await page.goto("/");
    // If no accounts are connected, the welcome empty state should appear
    const hasWelcome = await page.getByText("Welcome to DR Orchestrator").isVisible().catch(() => false);

    if (hasWelcome) {
      await expect(page.getByText("Connect your IBM Cloud account to get started.")).toBeVisible();
      await expect(page.getByRole("button", { name: "Connect Account" })).toBeVisible();
    }
  });

  test("settings page provides account connection form", async ({ page }) => {
    await page.goto("/settings");
    await page.getByRole("button", { name: "Connect Account" }).click();

    // Verify the onboarding form fields are present
    await expect(page.getByPlaceholder("e.g. Production")).toBeVisible();
    await expect(page.getByPlaceholder("e.g. a1b2c3d4e5f6")).toBeVisible();
    await expect(page.getByPlaceholder("Enter API key")).toBeVisible();
  });
});
