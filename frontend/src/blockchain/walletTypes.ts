/**
 * Stage 13 shared types for the Sepolia wallet integration (Model B: individual
 * MetaMask wallets). Framework-agnostic so the logic can be unit-tested without
 * React or a DOM.
 */

/** Minimal EIP-1193 provider surface we rely on (MetaMask and compatible wallets). */
export interface Eip1193Provider {
  request(args: { method: string; params?: unknown[] | object }): Promise<unknown>;
  on?(event: string, handler: (...args: unknown[]) => void): void;
  removeListener?(event: string, handler: (...args: unknown[]) => void): void;
  isMetaMask?: boolean;
  providers?: Eip1193Provider[];
}

export type WalletErrorKind =
  | "no_provider"
  | "user_rejected"
  | "request_pending"
  | "wrong_network"
  | "unauthorized"
  | "expired"
  | "unknown";

export interface NormalizedWalletError {
  kind: WalletErrorKind;
  message: string;
  code?: number;
}

export interface WalletConnection {
  address: string;
  chainId: number;
}

export interface TransactionReceipt {
  transactionHash: string;
  status: string;
  blockNumber: string;
  [key: string]: unknown;
}

export interface SendContractTxParams {
  provider: Eip1193Provider;
  to: string;
  from: string;
  data: string;
  chainId: number;
  value?: string;
  timeoutMs?: number;
  intervalMs?: number;
}

export interface SendContractTxResult {
  txHash: string;
  receipt: TransactionReceipt;
}