import { test, expect } from "@playwright/test";
import { installApiMocks, TEST_USERS } from "./fixtures/mockApi";
import { expectDashboard, expectLoginScreen, loginViaUi } from "./fixtures/helpers";

test.describe("Authentication", () => {
  test("login page renders", async ({ page }) => {
    await installApiMocks(page, { role: "Manufacturer" });
    await page.goto("/");
    await expectLoginScreen(page);
    await expect(page.getByPlaceholder("e.g. admin_user")).toBeVisible();
    await expect(page.getByPlaceholder("••••••••")).toBeVisible();
    await expect(page.getByRole("button", { name: "Authorize Access" })).toBeVisible();
  });

  test("valid login navigates to the manufacturer dashboard", async ({ page }) => {
    await installApiMocks(page, { role: "Manufacturer" });
    await page.goto("/");
    await loginViaUi(page, "Manufacturer");
    await expect(page).toHaveURL(/\/manufacturer$/);
    await expectDashboard(page, "Manufacturer");
    await expect(page.getByText("FACILITY-SECURE-ECDSA")).toBeVisible();
    // Session token persisted to storage.
    const stored = await page.evaluate(() => window.localStorage.getItem("token"));
    expect(stored).toBe(`e2e-token-manufacturer`);
  });

  test("invalid login shows an error message", async ({ page }) => {
    await installApiMocks(page, {
      role: "Manufacturer",
      login: { status: 401, body: { detail: "Invalid password" } },
    });
    await page.goto("/");
    await page.getByPlaceholder("e.g. admin_user").fill(TEST_USERS.Manufacturer.username);
    await page.getByPlaceholder("••••••••").fill("wrong-password");
    await page.getByRole("button", { name: "Authorize Access" }).click();
    await expect(page.getByText("Invalid password")).toBeVisible();
    // Still on the login screen.
    await expectLoginScreen(page);
  });

  test("logout clears the session and returns to login", async ({ page }) => {
    await installApiMocks(page, { role: "Pharmacy" });
    await page.goto("/");
    await loginViaUi(page, "Pharmacy");
    await expectDashboard(page, "Pharmacy");
    await page.getByRole("button", { name: "Exit Session" }).click();
    await expectLoginScreen(page);
    const stored = await page.evaluate(() => window.localStorage.getItem("token"));
    expect(stored).toBeNull();
  });

  test("protected route redirects unauthenticated users to login", async ({ page }) => {
    await installApiMocks(page, { role: "Manufacturer" });
    await page.goto("/manufacturer");
    await expectLoginScreen(page);
    await expect(page).toHaveURL(/\/$/);
  });

  test("protected route blocks the wrong role and redirects to own dashboard", async ({ page }) => {
    // The RBAC guard raises an alert(); dismiss it before navigation.
    page.on("dialog", (d) => d.dismiss());
    // Authenticate as Manufacturer, then attempt the Hospital route.
    const { seedSessionAndGoto } = await import("./fixtures/helpers");
    await seedSessionAndGoto(page, "Manufacturer", "/hospital");
    await expect(page).toHaveURL(/\/manufacturer$/);
    await expect(page.getByText("FACILITY-SECURE-ECDSA")).toBeVisible();
  });
});