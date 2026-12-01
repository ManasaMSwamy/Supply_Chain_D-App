/**
 * Pure presentation helpers for Sepolia verification display.
 * Kept dependency-free so they can be unit-tested with `npx tsx`.
 */

export const SEPOLIA_CHAIN_ID = 11155111;
export const GANACHE_CHAIN_ID = 1337;

export type VerificationStatus = "VERIFIED" | "NOT FOUND" | "UNAVAILABLE";

/** Human-readable network name for a chain id. */
export function networkName(chainId?: number | null): string {
  if (chainId === SEPOLIA_CHAIN_ID) return "Sepolia";
  if (chainId === GANACHE_CHAIN_ID) return "Ganache (legacy)";
  if (chainId === null || chainId === undefined) return "Unknown";
  return `Chain ${chainId}`;
}

export function isSepolia(chainId?: number | null): boolean {
  return chainId === SEPOLIA_CHAIN_ID;
}

/** Only an explicit VERIFIED status counts as verified — never infer it. */
export function isVerified(status?: string | null): boolean {
  return status === "VERIFIED";
}

export function statusLabel(status?: string | null): string {
  if (status === "VERIFIED") return "VERIFIED";
  if (status === "NOT FOUND") return "NOT FOUND";
  if (status === "UNAVAILABLE") return "UNAVAILABLE";
  return "UNAVAILABLE";
}

/** Short, copy-friendly transaction hash (keeps 0x + first/last chars). */
export function shortHash(hash?: string | null): string {
  if (!hash) return "Not available";
  if (hash.length <= 20) return hash;
  return `${hash.slice(0, 10)}…${hash.slice(-8)}`;
}

export interface TxProvenance {
  blockchain_chain_id?: number | null;
  blockchain_tx_hash?: string | null;
  sepolia_tx_hash?: string | null;
  legacy_tx_hash?: string | null;
  legacy_tx_source?: string | null;
}

/** Split Sepolia vs legacy Ganache tx hashes for separate display. */
export function splitTxHashes(r: TxProvenance): {
  sepoliaTxHash: string | null;
  legacyTxHash: string | null;
  legacyTxSource: string | null;
} {
  const sepoliaTxHash = isSepolia(r.blockchain_chain_id)
    ? r.sepolia_tx_hash ?? r.blockchain_tx_hash ?? null
    : null;
  const legacyTxHash = isSepolia(r.blockchain_chain_id)
    ? r.legacy_tx_hash ?? null
    : r.legacy_tx_hash ?? r.blockchain_tx_hash ?? null;
  return {
    sepoliaTxHash,
    legacyTxHash,
    legacyTxSource: legacyTxHash ? r.legacy_tx_source ?? "legacy-ganache" : null,
  };
}