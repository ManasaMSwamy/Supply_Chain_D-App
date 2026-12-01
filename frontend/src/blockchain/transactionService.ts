/**
 * Stage 13: send a contract transaction from the user's own wallet (Model B) and
 * wait for a mined receipt. The backend never signs; the wallet does.
 *
 * Calldata is supplied by the caller (``data``). This keeps the module free of
 * any ABI/keccak dependency. The caller is responsible for encoding the method
 * selector + arguments (e.g. on the server or via a future encoder module).
 *
 * A transaction is only reported successful after the receipt is mined with
 * status 0x1 — a returned hash alone is never treated as success.
 */
import type {
  Eip1193Provider,
  SendContractTxParams,
  SendContractTxResult,
  TransactionReceipt,
} from "./walletTypes";
import { isSepoliaChainId, toHexChainId } from "./sepoliaConfig";

export class TransactionError extends Error {
  code?: number;
  constructor(message: string, code?: number) {
    super(message);
    this.name = "TransactionError";
    Object.setPrototypeOf(this, TransactionError.prototype);
    this.code = code;
  }
}

/** Poll for a mined receipt until ``timeoutMs`` elapses. */
export async function waitForReceipt(
  provider: Eip1193Provider,
  txHash: string,
  timeoutMs = 120000,
  intervalMs = 4000,
): Promise<TransactionReceipt> {
  const start = Date.now();
  // Allow tests to use tiny intervals without real waiting.
  for (;;) {
    const receipt = (await provider.request({
      method: "eth_getTransactionReceipt",
      params: [txHash],
    })) as TransactionReceipt | null;
    if (receipt && receipt.blockNumber) return receipt;
    if (Date.now() - start >= timeoutMs) {
      throw new TransactionError("Timed out waiting for the transaction to be mined.");
    }
    await delay(intervalMs);
  }
}

/**
 * Send a contract transaction and wait for a successful receipt.
 * Throws TransactionError on wrong network, missing contract, rejection, revert,
 * or timeout.
 */
export async function sendContractTransaction(
  params: SendContractTxParams,
): Promise<SendContractTxResult> {
  const { provider, to, from, data, chainId } = params;
  const timeoutMs = params.timeoutMs ?? 120000;
  const intervalMs = params.intervalMs ?? 4000;

  const activeChain = await getActiveChainId(provider);
  if (!isSepoliaChainId(activeChain)) {
    throw new TransactionError(
      `Wallet is on chain ${activeChain}; Sepolia (${chainId}) is required.`,
    );
  }
  if (activeChain !== chainId) {
    throw new TransactionError(
      `Wallet chain ${activeChain} does not match expected chain ${chainId}.`,
    );
  }

  const code = (await provider.request({
    method: "eth_getCode",
    params: [to, "latest"],
  })) as string;
  if (!code || code === "0x" || code === "0x0") {
    throw new TransactionError("No contract bytecode at the target address.");
  }

  let txHash: string;
  try {
    txHash = (await provider.request({
      method: "eth_sendTransaction",
      params: [
        {
          from,
          to,
          data,
          value: params.value ?? "0x0",
          chainId: toHexChainId(chainId),
        },
      ],
    })) as string;
  } catch (error) {
    const e = error as { code?: number; message?: string };
    throw new TransactionError(e?.message || "Transaction was rejected by the wallet.", e?.code);
  }

  const receipt = await waitForReceipt(provider, txHash, timeoutMs, intervalMs);
  const status = receipt.status ? parseInt(receipt.status, 16) : 0;
  if (status !== 1) {
    throw new TransactionError(`Transaction reverted (status=${receipt.status}).`);
  }
  return { txHash, receipt };
}

async function getActiveChainId(provider: Eip1193Provider): Promise<number> {
  const chainIdHex = (await provider.request({ method: "eth_chainId" })) as string;
  return chainIdHex.startsWith("0x") ? parseInt(chainIdHex, 16) : Number(chainIdHex);
}

/**
 * Ask the backend to independently verify the receipt before the UI treats the
 * operation as synced. Returns the backend's VERIFIED payload.
 */
export async function verifyReceiptOnBackend(
  token: string,
  payload: { txHash: string; method: string; args: unknown[] },
): Promise<{ status: string; tx_hash: string; chain_id: number }> {
  const res = await fetch("/api/wallet/verify-receipt", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      tx_hash: payload.txHash,
      method: payload.method,
      args: payload.args,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new TransactionError(data?.detail || "Backend receipt verification failed.");
  }
  if (data?.status !== "VERIFIED") {
    throw new TransactionError("Backend did not verify the transaction receipt.");
  }
  return data;
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}