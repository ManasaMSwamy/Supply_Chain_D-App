import { test, expect } from "@playwright/test";
import { seedSessionAndGoto } from "./fixtures/helpers";

// ML-style payload consumed by src/components/SpoilageRiskCard.tsx
const ML_VALID = {
  batch_id: "batch-e2e-0001",
  batch_number: "BATCH-E2E-0001",
  medicine_name: "E2E Test Medicine",
  cold_chain: { status: "OK" },
  ml: { risk_category: "LOW_RISK", risk_score: 0.05 },
  model_version: "1.0.0-proto",
  limitations: "Experimental prototype; not confirmed spoilage.",
};

async function openManufacturerSpoilage(page: import("@playwright/test").Page) {
  await seedSessionAndGoto(page, "Manufacturer", "/manufacturer");
  await page.locator("#sidebar-tab-spoilage_prediction").click();
  await expect(page.getByText("Experimental Spoilage Prediction")).toBeVisible();
}

function spoilageSelect(page: import("@playwright/test").Page) {
  // The spoilage batch <select> is the only non-required select that lists batches
  // (the custody-transfer select is `required`).
  return page
    .locator("select:not([required])")
    .filter({ has: page.getByRole("option", { name: "BATCH-E2E-0001" }) });
}

test.describe("Spoilage prediction", () => {
  test("experimental disclosure is always visible", async ({ page }) => {
    await openManufacturerSpoilage(page);
    await expect(page.getByText(/NOT CONFIRMED MEDICINE SPOILAGE/)).toBeVisible();
  });

  test("renders the prediction card for a valid response", async ({ page }) => {
    await seedSessionAndGoto(page, "Manufacturer", "/manufacturer", {
      spoilage: { body: ML_VALID },
    });
    await page.locator("#sidebar-tab-spoilage_prediction").click();
    await spoilageSelect(page).selectOption("batch-e2e-0001");

    await expect(page.getByText("Spoilage Risk (Experimental)")).toBeVisible();
    await expect(page.getByText("Model: 1.0.0-proto")).toBeVisible();
    await expect(page.getByText("ML risk: LOW_RISK")).toBeVisible();
  });

  test("NO_DATA state does not crash and keeps the disclosure", async ({ page }) => {
    const issues: string[] = [];
    page.on("pageerror", (e) => issues.push(String(e)));
    await seedSessionAndGoto(page, "Manufacturer", "/manufacturer", {
      spoilage: {
        body: {
          batch_id: "batch-e2e-0001",
          batch_number: "BATCH-E2E-0001",
          medicine_name: "E2E Test Medicine",
          prediction_status: "NO_DATA",
          risk_score: null,
          data_available: false,
          reason: "No IoT telemetry is available for this batch.",
        },
      },
    });
    await page.locator("#sidebar-tab-spoilage_prediction").click();
    await spoilageSelect(page).selectOption("batch-e2e-0001");

    // No crash; the experimental disclosure remains on screen.
    await expect(page.getByText(/NOT CONFIRMED MEDICINE SPOILAGE/)).toBeVisible();
    // Never assert a confirmed spoilage verdict for missing data.
    await expect(page.getByText("High Spoilage Risk")).toHaveCount(0);
    expect(issues).toHaveLength(0);
  });

  test("INSUFFICIENT_DATA is presented without a spoilage verdict", async ({ page }) => {
    await seedSessionAndGoto(page, "Manufacturer", "/manufacturer", {
      spoilage: {
        body: {
          batch_id: "batch-e2e-0001",
          batch_number: "BATCH-E2E-0001",
          medicine_name: "E2E Test Medicine",
          cold_chain: { status: "INSUFFICIENT_DATA", reason: "no_readings" },
          ml: { risk_category: "INSUFFICIENT_DATA", reason: "no_readings" },
          model_version: "1.0.0-proto",
          limitations: "Experimental prototype; insufficient telemetry.",
        },
      },
    });
    await page.locator("#sidebar-tab-spoilage_prediction").click();
    await spoilageSelect(page).selectOption("batch-e2e-0001");

    await expect(page.getByText("ML risk: INSUFFICIENT_DATA")).toBeVisible();
    await expect(page.getByText(/NOT CONFIRMED MEDICINE SPOILAGE/)).toBeVisible();
  });

  test("API failure surfaces an error state", async ({ page }) => {
    await seedSessionAndGoto(page, "Manufacturer", "/manufacturer", {
      spoilage: { status: 500, body: { detail: "Prediction failed" } },
    });
    await page.locator("#sidebar-tab-spoilage_prediction").click();
    await spoilageSelect(page).selectOption("batch-e2e-0001");

    await expect(page.getByText("Prediction API returned 500")).toBeVisible();
    // No stale card is shown on failure.
    await expect(page.getByText("Spoilage Risk (Experimental)")).toHaveCount(0);
  });

  test("unauthorized access surfaces an error state", async ({ page }) => {
    await seedSessionAndGoto(page, "Manufacturer", "/manufacturer", {
      spoilage: { status: 401, body: { detail: "Not authenticated" } },
    });
    await page.locator("#sidebar-tab-spoilage_prediction").click();
    await spoilageSelect(page).selectOption("batch-e2e-0001");

    await expect(page.getByText("Prediction API returned 401")).toBeVisible();
  });

  test("loading state is shown while the request is in flight", async ({ page }) => {
    await seedSessionAndGoto(page, "Manufacturer", "/manufacturer", {
      spoilage: { body: ML_VALID, delayMs: 1500 },
    });
    await page.locator("#sidebar-tab-spoilage_prediction").click();
    await spoilageSelect(page).selectOption("batch-e2e-0001");

    await expect(page.getByText("Loading prediction...")).toBeVisible();
    // Eventually resolves to the card.
    await expect(page.getByText("Spoilage Risk (Experimental)")).toBeVisible({ timeout: 10000 });
  });
});