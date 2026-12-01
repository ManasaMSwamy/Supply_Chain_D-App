/**
 * Stage 16: MetaMask-signed contract deployment (client-side, Model B).
 *
 * The deployer account in MetaMask signs and broadcasts the deployment; no
 * private key is ever handled by the app. Deployment data is the contract
 * creation bytecode (no `to` field). A transaction hash alone is never treated
 * as success — the mined receipt must have status 1 and a contractAddress.
 */
import type { Eip1193Provider } from "./walletTypes";
import { isSepoliaChainId, toHexChainId } from "./sepoliaConfig";
import { waitForReceipt } from "./transactionService";

export interface DeployParams {
  bytecode: string;
  chainId: number;
  from?: string;
  expectedDeployer?: string;
  timeoutMs?: number;
  intervalMs?: number;
}

export interface DeployResult {
  txHash: string;
  contractAddress: string;
  blockNumber: string;
}

export type DeployStatus = "AWAITING_WALLET_SIGNATURE" | "SUBMITTED" | "PENDING_CONFIRMATION" | "CONFIRMED" | "FAILED";

export class DeployError extends Error {
  code?: number;
  constructor(message: string, code?: number) {
    super(message);
    this.name = "DeployError";
    Object.setPrototypeOf(this, DeployError.prototype);
    this.code = code;
  }
}

/** Validate that a string is 0x-prefixed even-length hex (deployment bytecode). */
export function validateDeploymentBytecode(bytecode: string): void {
  if (typeof bytecode !== "string" || !bytecode.startsWith("0x")) {
    throw new DeployError("Bytecode must be a 0x-prefixed hex string.");
  }
  const raw = bytecode.slice(2);
  if (raw.length === 0) throw new DeployError("Bytecode is empty.");
  if (raw.length % 2 !== 0) throw new DeployError("Bytecode has odd length.");
  if (!/^[0-9a-fA-F]+$/.test(raw)) throw new DeployError("Bytecode is not valid hex.");
  if (/^0+$/.test(raw)) throw new DeployError("Bytecode is all zeros.");
}

async function activeChainId(provider: Eip1193Provider): Promise<number> {
  const hex = (await provider.request({ method: "eth_chainId" })) as string;
  return hex.startsWith("0x") ? parseInt(hex, 16) : Number(hex);
}

/**
 * Deploy the contract via the connected MetaMask account.
 * Throws DeployError on wrong network, invalid bytecode, rejection, revert,
 * timeout, or a receipt without a contract address.
 */
export async function sendDeployTransaction(
  provider: Eip1193Provider | null,
  params: DeployParams,
  onStatus?: (status: DeployStatus, detail?: string) => void,
): Promise<DeployResult> {
  if (!provider) {
    throw new DeployError("No Ethereum wallet detected. Install MetaMask or open this page in your wallet's browser.");
  }
  validateDeploymentBytecode(params.bytecode);

  const chain = await activeChainId(provider);
  if (!isSepoliaChainId(chain) || chain !== params.chainId) {
    throw new DeployError(`Wallet is on chain ${chain}; Sepolia (${params.chainId}) is required.`);
  }

  const from =
    params.from ??
    ((await provider.request({ method: "eth_requestAccounts" })) as string[])?.[0];
  if (!from) throw new DeployError("No account returned by wallet.");

  // When an intended deployer is known, the connected account must match it.
  if (params.expectedDeployer && from.toLowerCase() !== params.expectedDeployer.toLowerCase()) {
    throw new DeployError(
      `Connected account ${from} does not match the intended deployer ${params.expectedDeployer}.`,
    );
  }

  onStatus?.("AWAITING_WALLET_SIGNATURE");
  let txHash: string;
  try {
    txHash = (await provider.request({
      method: "eth_sendTransaction",
      params: [
        {
          from,
          data: params.bytecode,
          chainId: toHexChainId(params.chainId),
        },
      ],
    })) as string;
  } catch (error) {
    const e = error as { code?: number; message?: string };
    onStatus?.("FAILED", e?.message);
    throw new DeployError(e?.message || "Deployment was rejected by the wallet.", e?.code);
  }

  onStatus?.("SUBMITTED", txHash);
  onStatus?.("PENDING_CONFIRMATION", txHash);
  const receipt = await waitForReceipt(provider, txHash, params.timeoutMs ?? 120000, params.intervalMs ?? 4000);
  const status = receipt.status ? parseInt(receipt.status, 16) : 0;
  if (status !== 1) {
    onStatus?.("FAILED", `Deployment reverted (status=${receipt.status}).`);
    throw new DeployError(`Deployment reverted (status=${receipt.status}).`);
  }
  const contractAddress = (receipt as { contractAddress?: string }).contractAddress;
  if (!contractAddress) {
    onStatus?.("FAILED", "Receipt did not include a contract address.");
    throw new DeployError("Receipt did not include a contract address.");
  }
  onStatus?.("CONFIRMED", contractAddress);
  return { txHash, contractAddress, blockNumber: receipt.blockNumber };
}