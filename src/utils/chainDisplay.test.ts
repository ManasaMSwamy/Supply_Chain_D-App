/**
 * Chain display helper tests. Run: npx tsx src/utils/chainDisplay.test.ts
 */
import {
  SEPOLIA_CHAIN_ID,
  GANACHE_CHAIN_ID,
  networkName,
  isSepolia,
  isVerified,
  statusLabel,
  shortHash,
  splitTxHashes,
} from "./chainDisplay";

function assert(cond: boolean, msg: string) {
  if (!cond) throw new Error(msg);
}

assert(networkName(SEPOLIA_CHAIN_ID) === "Sepolia", "sepolia name");
assert(networkName(GANACHE_CHAIN_ID) === "Ganache (legacy)", "ganache name");
assert(networkName(null) === "Unknown", "unknown name");
assert(isSepolia(SEPOLIA_CHAIN_ID) === true, "isSepolia true");
assert(isSepolia(GANACHE_CHAIN_ID) === false, "isSepolia false");

assert(isVerified("VERIFIED") === true, "verified true");
assert(isVerified("NOT FOUND") === false, "not found not verified");
assert(isVerified("UNAVAILABLE") === false, "unavailable not verified");
assert(isVerified(undefined) === false, "undefined not verified");
assert(statusLabel("NOT FOUND") === "NOT FOUND", "status label not found");
assert(statusLabel("UNAVAILABLE") === "UNAVAILABLE", "status label unavailable");

assert(shortHash(null) === "Not available", "short hash null");
assert(shortHash("0x1234567890abcdef1234").includes("…"), "short hash truncates");

const sepoliaSplit = splitTxHashes({
  blockchain_chain_id: SEPOLIA_CHAIN_ID,
  sepolia_tx_hash: "0xsep",
  legacy_tx_hash: null,
});
assert(sepoliaSplit.sepoliaTxHash === "0xsep", "sepolia tx split");
assert(sepoliaSplit.legacyTxHash === null, "no legacy on sepolia");

const legacySplit = splitTxHashes({
  blockchain_chain_id: GANACHE_CHAIN_ID,
  blockchain_tx_hash: "0xold",
});
assert(legacySplit.sepoliaTxHash === null, "no sepolia on legacy");
assert(legacySplit.legacyTxHash === "0xold", "legacy tx split");
assert(legacySplit.legacyTxSource === "legacy-ganache", "legacy source");

console.log("chainDisplay tests: OK");