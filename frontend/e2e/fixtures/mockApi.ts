import type { Page, Route } from "@playwright/test";

// ---------------------------------------------------------------------------
// Isolated test accounts / fixtures.
// These are SYNCHRONOUS test fixtures used only to drive the UI. They never
// touch the production database, blockchain, or IPFS.
// ---------------------------------------------------------------------------
export type Role = "Admin" | "Manufacturer" | "Distributor" | "Pharmacy" | "Hospital";

export const TEST_USERS: Record<Role, { username: string; password: string }> = {
  Admin: { username: "e2e_admin", password: "E2eAdminPass123!" },
  Manufacturer: { username: "e2e_mfr", password: "E2eMfrPass123!" },
  Distributor: { username: "e2e_dist", password: "E2eDistPass123!" },
  Pharmacy: { username: "e2e_pharm", password: "E2ePharmPass123!" },
  Hospital: { username: "e2e_hosp", password: "E2eHospPass123!" },
};

export const DASHBOARD_SUBTITLE: Record<Role, string> = {
  Admin: "Global Supply Analytics",
  Manufacturer: "FACILITY-SECURE-ECDSA",
  Distributor: "GDP-DISTRIBUTION-NODE",
  Pharmacy: "PHARMA_COUNTER",
  Hospital: "CLINIC_TERMINAL",
};

export const ROLE_PATH: Record<Role, string> = {
  Admin: "/admin",
  Manufacturer: "/manufacturer",
  Distributor: "/distributor",
  Pharmacy: "/pharmacy",
  Hospital: "/hospital",
};

export interface MockUser {
  id: string;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  approval_status: string;
}

export function makeUser(role: Role): MockUser {
  const u = TEST_USERS[role];
  return {
    id: `user-${role.toLowerCase()}`,
    username: u.username,
    email: `${u.username}@example.test`,
    role,
    is_active: true,
    approval_status: "Approved",
  };
}

const SUMMARY = {
  total_batches: 12,
  total_telemetry_points: 480,
  active_alerts_count: 1,
  batches_by_status: { Created: 4, InTransit: 5, Delivered: 2, Recalled: 1 },
  registered_iot_devices: 6,
  online_iot_devices: 5,
  unsafe_batches_count: 0,
};

const BATCH = {
  id: "batch-e2e-0001",
  batch_number: "BATCH-E2E-0001",
  medicine_id: "med-e2e-0001",
  medicine_name: "E2E Test Medicine",
  manufacturer_id: "user-manufacturer",
  current_owner_id: "user-manufacturer",
  quantity: 100,
  status: "Created",
  manufacture_date: "2026-01-01",
  expiry_date: "2027-01-01",
  blockchain_registration_status: "SUCCESS",
  ipfs_hash: null,
};

const MEDICINE = {
  id: "med-e2e-0001",
  name: "E2E Test Medicine",
  code: "E2E-MED-001",
  min_temp: 2,
  max_temp: 8,
  min_humidity: 30,
  max_humidity: 60,
};

// Endpoints that are safe to answer with an empty collection.
const EMPTY_COLLECTION_PATHS = [
  "/api/alerts",
  "/api/alerts/active",
  "/api/users",
  "/api/users/hospitals",
  "/api/admin/registrations",
  "/api/admin/medicines",
  "/api/ai/suggestions",
  "/api/redistribution/requests",
  "/api/redistribution/history",
  "/api/batches/expiry",
  "/api/iot-devices",
  "/api/blockchain/all",
  "/api/ipfs/files",
  "/api/tracking",
  "/api/telemetry",
  "/api/reports/daily",
  "/api/reports/weekly",
  "/api/reports/monthly",
  "/api/reports/shipments",
  "/api/reports/medicines",
];

export interface MockOptions {
  role: Role;
  /** Batch list returned by GET /api/batches */
  batches?: any[];
  /** Spoilage prediction payload override (path matched by substring) */
  spoilage?: { status?: number; body: any; delayMs?: number };
  /** Force every unknown /api GET to fail (for failure-state tests) */
  failAllApi?: boolean;
  /** Override the POST /api/auth/login response (e.g. invalid credentials) */
  login?: { status: number; body: any };
}

function json(route: Route, status: number, body: any) {
  return route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  });
}

function matchPath(pathname: string, exact: string): boolean {
  return pathname === exact || pathname.startsWith(exact + "?") || pathname.startsWith(exact + "/");
}

/**
 * Install deterministic API mocks for the given role. All responses are
 * synthesized fixtures; no real backend is contacted.
 */
export async function installApiMocks(page: Page, opts: MockOptions): Promise<void> {
  const user = makeUser(opts.role);
  const token = `e2e-token-${opts.role.toLowerCase()}`;
  const batches = opts.batches ?? [BATCH];
  const batchIds = new Set(batches.map((b) => String(b.id)));

  await page.route("**/api/**", async (route) => {
    const req = route.request();
    const method = req.method();
    const url = new URL(req.url());
    const pathname = url.pathname;

    // Auth --------------------------------------------------------------
    if (pathname === "/api/auth/login" && method === "POST") {
      if (opts.login) {
        return json(route, opts.login.status, opts.login.body);
      }
      return json(route, 200, {
        access_token: token,
        token_type: "bearer",
        user,
      });
    }
    if (pathname === "/api/auth/me" && method === "GET") {
      return json(route, 200, user);
    }
    if (pathname === "/api/auth/register" && method === "POST") {
      return json(route, 201, { success: true, message: "pending" });
    }

    if (opts.failAllApi) {
      return json(route, 500, { detail: "Simulated backend failure" });
    }

    // Batches -----------------------------------------------------------
    if (pathname === "/api/batches" && method === "GET") {
      return json(route, 200, batches);
    }
    if (pathname === "/api/batches/expiry" && method === "GET") {
      return json(route, 200, []);
    }
    // /api/batches/{id}/spoilage-prediction
    const spoilMatch = pathname.match(/^\/api\/batches\/([^/]+)\/spoilage-prediction$/);
    if (spoilMatch && method === "GET") {
      if (opts.spoilage) {
        if (opts.spoilage.delayMs) {
          await new Promise((r) => setTimeout(r, opts.spoilage.delayMs));
        }
        return json(route, opts.spoilage.status ?? 200, opts.spoilage.body);
      }
      return json(route, 200, {
        batch_id: decodeURIComponent(spoilMatch[1]),
        batch_number: BATCH.batch_number,
        medicine_name: BATCH.medicine_name,
        prediction_status: "LOW_RISK",
        risk_score: 0,
        prediction_label: "Low Spoilage Risk",
        reason: "Recent telemetry is within permitted storage limits.",
        temperature_status: "IN_RANGE",
        humidity_status: "IN_RANGE",
        latest_temperature: 5.0,
        latest_humidity: 45.0,
        allowed_temperature: "2-8 °C",
        allowed_humidity: "30-60 %",
        out_of_range_readings: 0,
        total_readings_analyzed: 10,
        latest_telemetry_timestamp: "2026-01-01T00:00:00",
        data_available: true,
      });
    }
    // /api/batches/{id}/timeline
    if (/^\/api\/batches\/[^/]+\/timeline$/.test(pathname) && method === "GET") {
      return json(route, 200, { timeline: [] });
    }
    // /api/batches/{id}
    const oneBatch = pathname.match(/^\/api\/batches\/([^/]+)$/);
    if (oneBatch && method === "GET") {
      const id = decodeURIComponent(oneBatch[1]);
      if (batchIds.has(id)) {
        const found = batches.find((b) => String(b.id) === id)!;
        return json(route, 200, found);
      }
      return json(route, 404, { detail: "Batch not found" });
    }

    // Summary / medicines ----------------------------------------------
    if (pathname === "/api/reports/summary" && method === "GET") {
      return json(route, 200, SUMMARY);
    }
    if (pathname === "/api/medicines" && method === "GET") {
      return json(route, 200, [MEDICINE]);
    }
    if (pathname === "/api/reports/audit" && method === "GET") {
      return json(route, 200, []);
    }

    // Spoilage / telemetry ---------------------------------------------
    if (/^\/api\/telemetry\/[^/]+$/.test(pathname) && method === "GET") {
      return json(route, 200, []);
    }
    if (/^\/api\/tracking\/[^/]+$/.test(pathname) && method === "GET") {
      return json(route, 200, { batch_id: "batch-e2e-0001", readings: [] });
    }

    // Blockchain / IPFS -------------------------------------------------
    if (/^\/api\/blockchain\/history\/[^/]+$/.test(pathname) && method === "GET") {
      return json(route, 200, []);
    }
    if (/^\/api\/ipfs\/resolve\/[^/]+$/.test(pathname) && method === "GET") {
      return json(route, 200, { ipfs_certificate_status: "NOT_AVAILABLE" });
    }

    // Generic empty collections ----------------------------------------
    for (const p of EMPTY_COLLECTION_PATHS) {
      if (matchPath(pathname, p)) {
        return json(route, 200, []);
      }
    }

    // Admin summaries return objects, not arrays.
    if (pathname === "/api/admin/summary" && method === "GET") {
      return json(route, 200, { total_pending: 0 });
    }
    if (pathname === "/api/admin/medicines-summary" && method === "GET") {
      return json(route, 200, { total_pending: 0 });
    }

    // Unknown GET: return a benign empty object so the UI does not crash.
    if (method === "GET") {
      return json(route, 200, {});
    }
    return json(route, 200, { ok: true });
  });
}