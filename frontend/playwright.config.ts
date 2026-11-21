import { defineConfig, devices } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Browser E2E configuration for PharmaTrack.
// Runs the *built* SPA (dist/) served by a minimal static server, with all
// /api traffic intercepted per-test. This keeps the suite deterministic and
// avoids touching the production MySQL database, Ganache chain or IPFS records.
//
// Run from the repository root:
//   npx vite build
//   npx playwright test --config frontend/playwright.config.ts
const REPO_ROOT = path.resolve(__dirname, "..");

export default defineConfig({
  testDir: path.join(__dirname, "e2e"),
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: [
    ["list"],
    ["json", { outputFile: path.join(__dirname, "e2e-results.json") }],
  ],
  use: {
    baseURL: "http://127.0.0.1:4173",
    headless: true,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command: "node frontend/e2e/serve-dist.mjs",
    cwd: REPO_ROOT,
    url: "http://127.0.0.1:4173",
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
    stdout: "pipe",
    stderr: "pipe",
  },
});