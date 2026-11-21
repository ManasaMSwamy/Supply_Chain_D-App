import { expect, type Page } from "@playwright/test";
import { installApiMocks, makeUser, type MockOptions, type Role, TEST_USERS } from "./mockApi";

/** Fill and submit the login form through the real UI. */
export async function loginViaUi(page: Page, role: Role): Promise<void> {
  const creds = TEST_USERS[role];
  await page.getByPlaceholder("e.g. admin_user").fill(creds.username);
  await page.getByPlaceholder("••••••••").fill(creds.password);
  await page.getByRole("button", { name: "Authorize Access" }).click();
}

/**
 * Build a structurally valid, non-expired pseudo-JWT so the app's client-side
 * expiry guard accepts it. It is never verified by a real backend (all /api
 * calls are mocked).
 */
export function pseudoJwt(role: Role): string {
  const b64 = (obj: unknown) =>
    Buffer.from(JSON.stringify(obj)).toString("base64url");
  const header = b64({ alg: "HS256", typ: "JWT" });
  const payload = b64({
    sub: TEST_USERS[role].username,
    role,
    exp: Math.floor(Date.now() / 1000) + 3600,
    iat: Math.floor(Date.now() / 1000),
  });
  return `${header}.${payload}.e2e-signature`;
}

/**
 * Seed an authenticated session directly into storage, then load a route.
 * Uses the real /api/auth/me bootstrap path so the app's own auth check runs.
 */
export async function seedSessionAndGoto(
  page: Page,
  role: Role,
  path: string,
  mock: Partial<MockOptions> = {}
): Promise<void> {
  const token = pseudoJwt(role);
  await installApiMocks(page, { role, ...mock });
  await page.addInitScript(
    ([t]) => {
      window.localStorage.setItem("token", t as string);
      window.sessionStorage.setItem("token", t as string);
    },
    [token]
  );
  await page.goto(path);
}

export async function expectLoginScreen(page: Page): Promise<void> {
  await expect(page.getByRole("heading", { name: "Authority Ledger Sign-In" })).toBeVisible();
}

export async function expectDashboard(page: Page, role: Role): Promise<void> {
  const user = makeUser(role);
  // Header shows the logged-in operator username.
  await expect(page.getByText(user.username, { exact: true }).first()).toBeVisible();
}

/** Attach listeners that record runtime console/network problems. */
export function collectRuntimeIssues(page: Page) {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const failedRequests: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(String(err)));
  page.on("requestfailed", (req) => {
    failedRequests.push(`${req.method()} ${req.url()} :: ${req.failure()?.errorText ?? "unknown"}`);
  });

  return {
    consoleErrors,
    pageErrors,
    failedRequests,
    /** Ignore benign aborts caused by navigation/teardown. */
    realFailedRequests() {
      return failedRequests.filter(
        (r) => !r.includes(":: net::ERR_ABORTED") && !r.includes(":: net::ERR_FAILED")
      );
    },
  };
}