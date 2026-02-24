import { test, expect } from "@playwright/test";

test.describe("Recovery Page", () => {
  test("loads with correct title and subtitle", async ({ page }) => {
    await page.goto("/recover");
    await expect(page.getByText("Recovery")).toBeVisible();
    await expect(page.getByText("Failover and failback operations")).toBeVisible();
  });

  test("shows Active Recovery tab as default", async ({ page }) => {
    await page.goto("/recover");
    const activeTab = page.getByRole("tab", { name: "Active Recovery" });
    await expect(activeTab).toBeVisible();
    await expect(activeTab).toHaveAttribute("aria-selected", "true");
  });

  test("shows History tab", async ({ page }) => {
    await page.goto("/recover");
    await expect(page.getByRole("tab", { name: "History" })).toBeVisible();
  });

  test("shows application selector dropdown in Active Recovery tab", async ({ page }) => {
    await page.goto("/recover");
    await expect(page.getByText("Select an application...")).toBeVisible();
  });

  test("shows Initiate Recovery button (disabled by default)", async ({ page }) => {
    await page.goto("/recover");
    const button = page.getByRole("button", { name: "Initiate Recovery" });
    await expect(button).toBeVisible();
    await expect(button).toBeDisabled();
  });

  test("can navigate to History tab", async ({ page }) => {
    await page.goto("/recover");
    await page.getByRole("tab", { name: "History" }).click();

    // History tab should show either recovery event list or empty state
    const hasEmpty = await page.getByText("No recovery events").isVisible().catch(() => false);
    const hasTable = await page.getByText("Application").isVisible().catch(() => false);

    expect(hasEmpty || hasTable).toBeTruthy();
  });
});
