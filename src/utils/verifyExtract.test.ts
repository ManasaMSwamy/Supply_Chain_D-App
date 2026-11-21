/**
 * Minimal payload extraction tests (node --test with tsx or ts-node not required; run via: npx tsx src/utils/verifyExtract.test.ts).
 * Keeps dependencies light; validates UUID/batch-number/URL/hyphen cases.
 */
import { extractBatchId, isVerificationResponseMatch } from "./verifyExtract";

function assert(cond: boolean, msg: string) {
  if (!cond) throw new Error(msg);
}

const uuid = "0249d3cd-5ad5-4230-bb4b-b257fbd7cf0c";
assert(extractBatchId(`https://example.com/verify/BAT-SDG-2026-0012`) === "BAT-SDG-2026-0012", "path batch number");
assert(extractBatchId(`https://example.com/verify/${encodeURIComponent("BAT-ABC-2026-0005")}`) === "BAT-ABC-2026-0005", "encoded hyphens");
assert(extractBatchId(`http://192.168.1.5:3000/verify/${uuid}`) === uuid, "uuid in path");
assert(extractBatchId(`/verify/BAT-X-1-2`) === "BAT-X-1-2", "relative path");
assert(extractBatchId(JSON.stringify({ batch_id: uuid })) === uuid, "json batch_id");
assert(extractBatchId(JSON.stringify({ batch_number: "BAT-SDG-2026-0012" })) === "BAT-SDG-2026-0012", "json batch_number");
assert(extractBatchId("https://x.test/verify?id=" + uuid) === uuid, "query id");
assert(extractBatchId("BAT-E2E-1789320204") === "BAT-E2E-1789320204", "plain batch");

assert(isVerificationResponseMatch(uuid, { id: uuid, batch_number: "BAT-SDG-2026-0012" }) === true, "uuid matches id");
assert(isVerificationResponseMatch("BAT-SDG-2026-0012", { id: uuid, batch_number: "BAT-SDG-2026-0012" }) === true, "batch matches number");
assert(isVerificationResponseMatch("OTHER", { id: uuid, batch_number: "BAT-SDG-2026-0012" }) === false, "mismatch rejects");
console.log("verifyExtract tests: OK");
