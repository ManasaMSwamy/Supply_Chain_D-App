/**
 * Stage 13 Sepolia network configuration + pure helpers.
 * No external dependencies; safe to import from tests and the browser.
 */

export const SEPOLIA_CHAIN_ID = 11155111;
export const SEPOLIA_CHAIN_ID_HEX = "0xaa36a7";

export const SEPOLIA_NETWORK = {
  chainId: SEPOLIA_CHAIN_ID_HEX,
  chainName: "Sepolia",
  nativeCurrency: { name: "Sepolia Ether", symbol: "ETH", decimals: 18 },
  rpcUrls: ["https://rpc.sepolia.org"],
  blockExplorerUrls: ["https://sepolia.etherscan.io"],
} as const;

/** True when the given (decimal or hex) chain id is Sepolia. */
export function isSepoliaChainId(chainId: number | string | null | undefined): boolean {
  if (chainId === null || chainId === undefined) return false;
  if (typeof chainId === "number") return chainId === SEPOLIA_CHAIN_ID;
  const parsed = chainId.startsWith("0x") ? parseInt(chainId, 16) : Number(chainId);
  return parsed === SEPOLIA_CHAIN_ID;
}

/** Convert a decimal chain id to the hex form wallets expect (e.g. 0xaa36a7). */
export function toHexChainId(chainId: number): string {
  return "0x" + chainId.toString(16);
}

/** Shorten an address for display: 0x1234...abcd. */
export function shortenAddress(address: string | null | undefined, chars = 6): string {
  if (!address) return "";
  if (address.length <= chars * 2 + 2) return address;
  return `${address.slice(0, chars + 2)}...${address.slice(-chars)}`;
}

/** Case-insensitive address equality (addresses are hex, not checksummed here). */
export function isSameAddress(a: string | null | undefined, b: string | null | undefined): boolean {
  if (!a || !b) return false;
  return a.toLowerCase() === b.toLowerCase();
}