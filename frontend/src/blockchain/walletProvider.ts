/**
 * Stage 13: injected EIP-1193 provider discovery (MetaMask extension and the
 * MetaMask in-app mobile browser). No external wallet SDKs are added; we use the
 * provider the wallet injects into the page.
 */
import type { Eip1193Provider } from "./walletTypes";

interface EthereumWindow {
  ethereum?: Eip1193Provider;
}

function ethereumWindow(): EthereumWindow | undefined {
  if (typeof window === "undefined") return undefined;
  return window as unknown as EthereumWindow;
}

/** True when the injected provider identifies itself as MetaMask. */
export function isMetaMask(provider: Eip1193Provider | null | undefined): boolean {
  return Boolean(provider?.isMetaMask);
}

/**
 * Return the best available injected provider. When multiple wallets are
 * installed, ``window.ethereum.providers`` lists them and we prefer MetaMask.
 * Returns null when no wallet is present.
 */
export function getInjectedProvider(): Eip1193Provider | null {
  const eth = ethereumWindow()?.ethereum;
  if (!eth) return null;
  if (Array.isArray(eth.providers) && eth.providers.length > 0) {
    const meta = eth.providers.find((p) => p.isMetaMask);
    return meta ?? eth.providers[0];
  }
  return eth;
}

/** True when any injected wallet is available. */
export function hasInjectedWallet(): boolean {
  return getInjectedProvider() !== null;
}