import { test, expect } from "@playwright/test";

test.describe("DR Tests Page", () => {
  test("loads with correct title and subtitle", async ({ page }) => {
    await page.goto("/test");
    await expect(page.getByText("DR Tests")).toBeVisible();
    await expect(page.getByText("Validate your disaster recovery readiness")).toBeVisible();
  });

  test("shows test tabs: Run Test, Test History, Schedules, Drills", async ({ page }) => {
    await page.goto("/test");
    await expect(page.getByRole("tab", { name: "Run Test" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Test History" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Schedules" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Drills" })).toBeVisible();
  });

  test("Run Test tab is selected by default", async ({ page }) => {
    await page.goto("/test");
    const runTestTab = page.getByRole("tab", { name: "Run Test" });
    await expect(runTestTab).toHaveAttribute("aria-selected", "true");
  });

  test("shows application selector in Run Test tab", async ({ page }) => {
    await page.goto("/test");
    await expect(page.getByText("Select Application")).toBeVisible();
    await expect(page.getByText("Choose an application...")).toBeVisible();
  });

  test("shows Run Sandbox Test button (disabled by default)", async ({ page }) => {
    await page.goto("/test");
    const button = page.getByRole("button", { name: "Run Sandbox Test" });
    await expect(button).toBeVisible();
    await expect(button).toBeDisabled();
  });

  test("shows sandbox test description", async ({ page }) => {
    await page.goto("/test");
    await expect(
      page.getByText("Run a non-destructive sandbox test against an application"),
    ).toBeVisible();
  });

  test("can navigate to Drills tab and see warning", async ({ page }) => {
    await page.goto("/test");
    await page.getByRole("tab", { name: "Drills" }).click();

    await expect(page.getByText("DR Drill (Live Cutover)")).toBeVisible();
    await expect(page.getByText("Production Impact")).toBeVisible();
  });

  test("can navigate to Schedules tab", async ({ page }) => {
    await page.goto("/test");
    await page.getByRole("tab", { name: "Schedules" }).click();

    await expect(page.getByText("Manage recurring test schedules")).toBeVisible();
    await expect(page.getByRole("button", { name: "Create Schedule" })).toBeVisible();
  });
});
