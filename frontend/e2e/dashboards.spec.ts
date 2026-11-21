import { test, expect } from "@playwright/test";
import type { Role } from "./fixtures/mockApi";
import { seedSessionAndGoto } from "./fixtures/helpers";

interface DashboardCase {
  role: Role;
  path: string;
  subtitle: string;
  username: string;
  navId: string;
  navName: string;
}

const CASES: DashboardCase[] = [
  {
    role: "Manufacturer",
    path: "/manufacturer",
    subtitle: "FACILITY-SECURE-ECDSA",
    username: "e2e_mfr",
    navId: "spoilage_prediction",
    navName: "Spoilage Prediction & Risk Analysis",
  },
  {
    role: "Distributor",
    path: "/distributor",
    subtitle: "GDP-DISTRIBUTION-NODE",
    username: "e2e_dist",
    navId: "tracking",
    navName: "Batch Telemetry Tracker",
  },
  {
    role: "Pharmacy",
    path: "/pharmacy",
    subtitle: "PHARMA_COUNTER",
    username: "e2e_pharm",
    navId: "spoilage",
    navName: "Spoilage Prediction",
  },
  {
    role: "Hospital",
    path: "/hospital",
    subtitle: "CLINIC_TERMINAL",
    username: "e2e_hosp",
    navId: "usage",
    navName: "Dose Usage Logbook",
  },
];

test.describe("Role dashboards", () => {
  for (const c of CASES) {
    test(`${c.role} dashboard renders and navigates`, async ({ page }) => {
      await seedSessionAndGoto(page, c.role, c.path);

      // Distinct dashboard marker + operator identity.
      await expect(page.getByText(c.subtitle, { exact: false }).first()).toBeVisible();
      await expect(page.getByText(c.username, { exact: true }).first()).toBeVisible();

      // Sidebar navigation is wired: clicking a node swaps the header title.
      const nav = page.locator(`#sidebar-tab-${c.navId}`);
      await expect(nav).toBeVisible();
      await nav.click();
      await expect(page.locator("h2").filter({ hasText: c.navName }).first()).toBeVisible();
    });

    test(`${c.role} dashboard has no uncaught runtime errors`, async ({ page }) => {
      const { collectRuntimeIssues } = await import("./fixtures/helpers");
      const issues = collectRuntimeIssues(page);
      await seedSessionAndGoto(page, c.role, c.path);
      await expect(page.getByText(c.subtitle, { exact: false }).first()).toBeVisible();
      await page.waitForTimeout(500);
      expect(issues.pageErrors, `page errors: ${issues.pageErrors.join("; ")}`).toHaveLength(0);
    });
  }
});