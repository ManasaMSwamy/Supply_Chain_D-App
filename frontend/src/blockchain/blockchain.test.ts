/**
 * Stage 13 frontend tests (run via: npx tsx frontend/src/blockchain/blockchain.test.ts).
 * Pure logic + fake EIP-1193 providers; no DOM or network required.
 */
import {
  SEPOLIA_CHAIN_ID,
  isSepoliaChainId,
  toHexChainId,
  shortenAddress,
  isSameAddress,
} from "./sepoliaConfig";
import { normalizeWalletError } from "./walletErrors";
import { sendContractTransaction, waitForReceipt, TransactionError } from "./transactionService";
import type { Eip1193Provider } from "./walletTypes";

function assert(cond: boolean, msg: string) {
  if (!cond) throw new Error(msg);
}

// --- sepoliaConfig ---
assert(isSepoliaChainId(SEPOLIA_CHAIN_ID) === true, "decimal sepolia");
assert(isSepoliaChainId("0xaa36a7") === true, "hex sepolia");
assert(isSepoliaChainId("11155111") === true, "string decimal sepolia");
assert(isSepoliaChainId(1) === false, "mainnet rejected");
assert(isSepoliaChainId(null) === false, "null rejected");
assert(toHexChainId(SEPOLIA_CHAIN_ID) === "0xaa36a7", "hex chain id");
assert(shortenAddress("0x1234567890abcdef1234567890abcdef12345678") === "0x123456...345678", "shorten");
assert(shortenAddress("") === "", "shorten empty");
assert(isSameAddress("0xABC", "0xabc") === true, "case-insensitive");
assert(isSameAddress("0xabc", null) === false, "null not same");

// --- walletErrors ---
assert(normalizeWalletError({ code: 4001 }).kind === "user_rejected", "4001 rejected");
assert(normalizeWalletError({ code: -32002 }).kind === "request_pending", "pending");
assert(normalizeWalletError({ code: 4900 }).kind === "wrong_network", "network");
assert(normalizeWalletError({ code: 4100 }).kind === "unauthorized", "unauthorized");
assert(normalizeWalletError(new Error("boom")).kind === "unknown", "unknown fallback");
assert(normalizeWalletError({ error: { code: 4001 } }).kind === "user_rejected", "nested code");

// --- fake provider helper ---
function makeProvider(handlers: Record<string, (args: any) => Promise<unknown>>): Eip1193Provider {
  return {
    request: async ({ method, params }) => {
      const h = handlers[method];
      if (!h) throw new Error(`no handler for ${method}`);
      return h(params);
    },
  };
}

const ADDR = "0x2222222222222222222222222222222222222222";

async function run() {
  // waitForReceipt: resolves when a receipt appears.
  const providerWithReceipt = makeProvider({
    eth_getTransactionReceipt: async () => ({ blockNumber: "0x10", status: "0x1", transactionHash: "0xabc" }),
  });
  const receipt = await waitForReceipt(providerWithReceipt, "0xabc", 1000, 1);
  assert(receipt.blockNumber === "0x10", "receipt resolved");

  // waitForReceipt: times out when no receipt.
  let timedOut = false;
  try {
    await waitForReceipt(makeProvider({ eth_getTransactionReceipt: async () => null }), "0xabc", 20, 5);
  } catch (e) {
    timedOut = e instanceof TransactionError;
  }
  assert(timedOut, "receipt timeout");

  // sendContractTransaction: success path.
  const okProvider = makeProvider({
    eth_chainId: async () => "0xaa36a7",
    eth_getCode: async () => "0x60016000",
    eth_sendTransaction: async () => "0xdeadbeef",
    eth_getTransactionReceipt: async () => ({ blockNumber: "0x1", status: "0x1", transactionHash: "0xdeadbeef" }),
  });
  const result = await sendContractTransaction({
    provider: okProvider,
    to: ADDR,
    from: "0x1111111111111111111111111111111111111111",
    data: "0xabcdef",
    chainId: SEPOLIA_CHAIN_ID,
    timeoutMs: 1000,
    intervalMs: 1,
  });
  assert(result.txHash === "0xdeadbeef", "send returns hash");
  assert(result.receipt.status === "0x1", "send returns receipt");

  // Wrong chain rejected.
  let wrongChain = false;
  try {
    await sendContractTransaction({
      provider: makeProvider({ eth_chainId: async () => "0x1" }),
      to: ADDR,
      from: "0x1111111111111111111111111111111111111111",
      data: "0x",
      chainId: SEPOLIA_CHAIN_ID,
    });
  } catch (e) {
    wrongChain = e instanceof TransactionError;
  }
  assert(wrongChain, "wrong chain rejected");

  // No contract code rejected.
  let noCode = false;
  try {
    await sendContractTransaction({
      provider: makeProvider({ eth_chainId: async () => "0xaa36a7", eth_getCode: async () => "0x" }),
      to: ADDR,
      from: "0x1111111111111111111111111111111111111111",
      data: "0x",
      chainId: SEPOLIA_CHAIN_ID,
    });
  } catch (e) {
    noCode = e instanceof TransactionError;
  }
  assert(noCode, "missing contract rejected");

  // Reverted receipt rejected.
  let reverted = false;
  try {
    await sendContractTransaction({
      provider: makeProvider({
        eth_chainId: async () => "0xaa36a7",
        eth_getCode: async () => "0x60",
        eth_sendTransaction: async () => "0xfeed",
        eth_getTransactionReceipt: async () => ({ blockNumber: "0x1", status: "0x0", transactionHash: "0xfeed" }),
      }),
      to: ADDR,
      from: "0x1111111111111111111111111111111111111111",
      data: "0x",
      chainId: SEPOLIA_CHAIN_ID,
      timeoutMs: 1000,
      intervalMs: 1,
    });
  } catch (e) {
    reverted = e instanceof TransactionError;
  }
  assert(reverted, "revert rejected");

  console.log("blockchain tests: OK");
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});