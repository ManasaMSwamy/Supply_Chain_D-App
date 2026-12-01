/**
 * Stage 13: wallet connection + Sepolia network management over EIP-1193.
 * Framework-agnostic; the React layer (WalletOwnership) calls these.
 */
import type { Eip1193Provider, WalletConnection } from "./walletTypes";
import { SEPOLIA_CHAIN_ID, SEPOLIA_CHAIN_ID_HEX, SEPOLIA_NETWORK, isSepoliaChainId } from "./sepoliaConfig";
import { getInjectedProvider } from "./walletProvider";
import { normalizeWalletError } from "./walletErrors";

/** Read the current chain id (decimal) from the wallet. */
export async function getChainId(provider: Eip1193Provider): Promise<number> {
  const chainIdHex = (await provider.request({ method: "eth_chainId" })) as string;
  return chainIdHex.startsWith("0x") ? parseInt(chainIdHex, 16) : Number(chainIdHex);
}

/** Request access and return the active account + chain id. */
export async function connectWallet(provider: Eip1193Provider | null = getInjectedProvider()): Promise<WalletConnection> {
  if (!provider) {
    throw new Error("No Ethereum wallet detected. Install MetaMask or open this page in your wallet's browser.");
  }
  try {
    const accounts = (await provider.request({ method: "eth_requestAccounts" })) as string[];
    if (!accounts || !accounts[0]) throw new Error("No account returned by wallet.");
    const chainId = await getChainId(provider);
    return { address: accounts[0], chainId };
  } catch (error) {
    throw new Error(normalizeWalletError(error).message);
  }
}

/** Ask the wallet to add the Sepolia network (used when switching fails with 4902). */
export async function addSepolia(provider: Eip1193Provider): Promise<void> {
  try {
    await provider.request({
      method: "wallet_addEthereumChain",
      params: [SEPOLIA_NETWORK],
    });
  } catch (error) {
    throw new Error(normalizeWalletError(error).message);
  }
}

/**
 * Ensure the wallet is on Sepolia. Switches when needed and adds the network if
 * the wallet does not know it yet. Throws a user-safe error otherwise.
 */
export async function ensureSepolia(provider: Eip1193Provider): Promise<number> {
  const chainId = await getChainId(provider);
  if (isSepoliaChainId(chainId)) return chainId;
  try {
    await provider.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: SEPOLIA_CHAIN_ID_HEX }],
    });
  } catch (error) {
    const code = (error as { code?: number })?.code;
    if (code === 4902) {
      await addSepolia(provider);
    } else {
      throw new Error(normalizeWalletError(error).message);
    }
  }
  const updated = await getChainId(provider);
  if (!isSepoliaChainId(updated)) {
    throw new Error(normalizeWalletError({ code: 4900 }).message);
  }
  return updated;
}

export interface ConnectionHandlers {
  onAccountsChanged?: (accounts: string[]) => void;
  onChainChanged?: (chainId: number) => void;
}

/**
 * Subscribe to accounts/chain changes. Returns an unsubscribe function. Safe to
 * call with providers that do not implement event subscription.
 */
export function subscribeWallet(provider: Eip1193Provider, handlers: ConnectionHandlers): () => void {
  const accountsChanged = (...args: unknown[]) => {
    const accounts = (args[0] as string[]) ?? [];
    handlers.onAccountsChanged?.(accounts);
  };
  const chainChanged = (...args: unknown[]) => {
    const chainId = args[0];
    const parsed = typeof chainId === "string" && chainId.startsWith("0x") ? parseInt(chainId, 16) : Number(chainId);
    handlers.onChainChanged?.(parsed);
  };
  provider.on?.("accountsChanged", accountsChanged);
  provider.on?.("chainChanged", chainChanged);
  return () => {
    provider.removeListener?.("accountsChanged", accountsChanged);
    provider.removeListener?.("chainChanged", chainChanged);
  };
}

export { SEPOLIA_CHAIN_ID };