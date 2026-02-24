import { test, expect } from "@playwright/test";

test.describe("Side Navigation", () => {
  test("navigates to Applications page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Applications" }).click();
    await expect(page).toHaveURL("/applications");
    await expect(page.getByText("Protected application groups")).toBeVisible();
  });

  test("navigates to Recovery page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Recovery" }).click();
    await expect(page).toHaveURL("/recover");
    await expect(page.getByText("Failover and failback operations")).toBeVisible();
  });

  test("navigates to DR Tests page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "DR Tests" }).click();
    await expect(page).toHaveURL("/test");
    await expect(page.getByText("Validate your disaster recovery readiness")).toBeVisible();
  });

  test("navigates to Reports page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Reports" }).click();
    await expect(page).toHaveURL("/reports");
    await expect(page.getByText("Compliance, analytics, and cost reporting")).toBeVisible();
  });

  test("navigates to Alerts page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Alerts" }).click();
    await expect(page).toHaveURL("/alerts");
    await expect(page.getByText("Active alerts and notifications")).toBeVisible();
  });

  test("navigates to Runbooks page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Runbooks" }).click();
    await expect(page).toHaveURL("/runbooks");
    await expect(page.getByText("Recovery runbooks and step sequences")).toBeVisible();
  });

  test("navigates to Settings page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Settings" }).click();
    await expect(page).toHaveURL("/settings");
    await expect(page.getByText("Account connections, notifications, and team")).toBeVisible();
  });

  test("navigates to MSP Dashboard page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "MSP" }).click();
    await expect(page).toHaveURL("/msp");
    await expect(page.getByText("Manage tenants and view aggregated metrics")).toBeVisible();
  });

  test("navigates back to Dashboard from side nav", async ({ page }) => {
    await page.goto("/settings");
    await page.getByRole("link", { name: "Dashboard" }).click();
    await expect(page).toHaveURL("/");
    await expect(page.getByText("DR confidence overview")).toBeVisible();
  });
});
