/**
 * Stage 14: high-level transaction executor for Model B (client-broadcast).
 *
 * Flow:
 *   prepareOperation  -> backend creates the operation intent (CREATED)
 *   signAndSubmit     -> wallet signs + broadcasts, then the backend independently
 *                        verifies the receipt and synchronizes records
 *
 * The wallet always approves each transaction explicitly; nothing is signed
 * automatically. A transaction hash alone is never treated as success — the
 * backend must return status CONFIRMED.
 */
import type { Eip1193Provider } from "./walletTypes";
import { encodeCall, type ChainMethod } from "./abiEncoder";
import { sendContractTransaction } from "./transactionService";
import { getInjectedProvider } from "./walletProvider";
import { ensureSepolia } from "./walletConnection";
import { normalizeWalletError } from "./walletErrors";

export type OpLifecycle =
  | "CREATED"
  | "AWAITING_WALLET_SIGNATURE"
  | "SUBMITTED"
  | "PENDING_CONFIRMATION"
  | "CONFIRMED"
  | "FAILED";

export interface PreparedOperation {
  operationId: string;
  method: ChainMethod;
  methodSignature: string;
  contractAddress: string;
  chainId: number;
  calldata: string;
  args: unknown[];
  status: OpLifecycle;
}

export interface ExecuteResult {
  status: OpLifecycle;
  txHash: string;
  operationId: string;
}

export class ExecutionError extends Error {
  code?: number;
  constructor(message: string, code?: number) {
    super(message);
    this.name = "ExecutionError";
    Object.setPrototypeOf(this, ExecutionError.prototype);
    this.code = code;
  }
}

export type StatusListener = (status: OpLifecycle, detail?: string) => void;

async function postJson<T>(url: string, token: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ExecutionError(data?.detail || "Request failed.");
  }
  return data as T;
}

/** Create the operation intent on the backend and encode calldata for preview. */
export async function prepareOperation(
  token: string,
  method: ChainMethod,
  args: unknown[],
): Promise<PreparedOperation> {
  const data = await postJson<{ operation_id: string; method_signature: string; contract_address: string; chain_id: number }>(
    "/api/chain/operations",
    token,
    { method, args },
  );
  const calldata = encodeCall(method, args);
  return {
    operationId: data.operation_id,
    method,
    methodSignature: data.method_signature,
    contractAddress: data.contract_address,
    chainId: data.chain_id,
    calldata,
    args,
    status: "CREATED",
  };
}

/**
 * Sign and submit a prepared operation. The wallet approval is explicit; the
 * backend independently verifies the receipt before CONFIRMED is reported.
 */
export async function signAndSubmit(
  token: string,
  prepared: PreparedOperation,
  provider: Eip1193Provider | null = getInjectedProvider(),
  onStatus?: StatusListener,
): Promise<ExecuteResult> {
  if (!provider) {
    throw new ExecutionError("No Ethereum wallet detected. Install MetaMask or open this page in your wallet's browser.");
  }

  onStatus?.("AWAITING_WALLET_SIGNATURE");
  const accounts = (await provider.request({ method: "eth_requestAccounts" })) as string[];
  const from = accounts?.[0];
  if (!from) throw new ExecutionError("No account returned by wallet.");

  // Enforce Sepolia before asking for a signature.
  await ensureSepolia(provider);

  onStatus?.("SUBMITTED");
  let txHash: string;
  try {
    const result = await sendContractTransaction({
      provider,
      to: prepared.contractAddress,
      from,
      data: prepared.calldata,
      chainId: prepared.chainId,
    });
    txHash = result.txHash;
  } catch (error) {
    const e = error as { message?: string; code?: number };
    onStatus?.("FAILED", e?.message);
    throw new ExecutionError(e?.message || "Transaction failed.", e?.code);
  }

  onStatus?.("PENDING_CONFIRMATION", txHash);
  try {
    const verified = await postJson<{ status: OpLifecycle; tx_hash: string }>(
      `/api/chain/operations/${prepared.operationId}/receipt`,
      token,
      { tx_hash: txHash },
    );
    if (verified.status !== "CONFIRMED") {
      onStatus?.("FAILED", "Backend did not confirm the transaction.");
      throw new ExecutionError("Backend did not confirm the transaction.");
    }
    onStatus?.("CONFIRMED", txHash);
    return { status: "CONFIRMED", txHash, operationId: prepared.operationId };
  } catch (error) {
    const e = error as { message?: string };
    onStatus?.("FAILED", e?.message);
    throw new ExecutionError(e?.message || "Receipt verification failed.");
  }
}

export { normalizeWalletError };