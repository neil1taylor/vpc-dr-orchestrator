import { test, expect } from "@playwright/test";

test.describe("Reports Page", () => {
  test("loads with correct title and subtitle", async ({ page }) => {
    await page.goto("/reports");
    await expect(page.getByText("Reports")).toBeVisible();
    await expect(page.getByText("Compliance, analytics, and cost reporting")).toBeVisible();
  });

  test("shows report tabs: Executive, Compliance, Cost", async ({ page }) => {
    await page.goto("/reports");
    await expect(page.getByRole("tab", { name: "Executive" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Compliance" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Cost" })).toBeVisible();
  });

  test("Executive tab is selected by default", async ({ page }) => {
    await page.goto("/reports");
    const executiveTab = page.getByRole("tab", { name: "Executive" });
    await expect(executiveTab).toHaveAttribute("aria-selected", "true");
  });

  test("shows Generate Report button", async ({ page }) => {
    await page.goto("/reports");
    await expect(page.getByRole("button", { name: /Generate Report/ })).toBeVisible();
  });

  test("shows report format selector (PDF/DOCX)", async ({ page }) => {
    await page.goto("/reports");
    await expect(page.getByText("PDF")).toBeVisible();
  });

  test("can navigate to Compliance tab", async ({ page }) => {
    await page.goto("/reports");
    await page.getByRole("tab", { name: "Compliance" }).click();

    const complianceTab = page.getByRole("tab", { name: "Compliance" });
    await expect(complianceTab).toHaveAttribute("aria-selected", "true");
  });

  test("can navigate to Cost tab", async ({ page }) => {
    await page.goto("/reports");
    await page.getByRole("tab", { name: "Cost" }).click();

    const costTab = page.getByRole("tab", { name: "Cost" });
    await expect(costTab).toHaveAttribute("aria-selected", "true");
  });
});
