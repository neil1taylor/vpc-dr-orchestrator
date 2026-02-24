import { test, expect } from "@playwright/test";

test.describe("Settings Page", () => {
  test("loads with correct title and subtitle", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.getByText("Settings")).toBeVisible();
    await expect(page.getByText("Account connections, notifications, and team")).toBeVisible();
  });

  test("shows Connect Account button", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.getByRole("button", { name: "Connect Account" })).toBeVisible();
  });

  test("shows Connected Accounts section", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.getByText("Connected Accounts")).toBeVisible();
  });

  test("shows Integrations section with tabs", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.getByText("Integrations")).toBeVisible();
    await expect(page.getByRole("tab", { name: "Slack" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "PagerDuty" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Notification Rules" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "API Keys" })).toBeVisible();
  });

  test("opens connect account form when button is clicked", async ({ page }) => {
    await page.goto("/settings");
    await page.getByRole("button", { name: "Connect Account" }).click();

    await expect(page.getByText("Connect IBM Cloud Account")).toBeVisible();
    await expect(page.getByLabelText("Account name")).toBeVisible();
    await expect(page.getByLabelText("IBM Cloud account ID")).toBeVisible();
    await expect(page.getByLabelText("API key")).toBeVisible();
  });

  test("connect account form has submit and cancel buttons", async ({ page }) => {
    await page.goto("/settings");
    await page.getByRole("button", { name: "Connect Account" }).click();

    await expect(page.getByRole("button", { name: "Connect" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Cancel" })).toBeVisible();
  });

  test("can navigate between integration tabs", async ({ page }) => {
    await page.goto("/settings");

    await page.getByRole("tab", { name: "PagerDuty" }).click();
    await page.getByRole("tab", { name: "Notification Rules" }).click();
    await page.getByRole("tab", { name: "API Keys" }).click();
    await page.getByRole("tab", { name: "Slack" }).click();
  });
});
