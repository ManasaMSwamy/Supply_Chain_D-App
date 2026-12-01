/**
 * Stage 16 MetaMask deploy tests (run via: npx tsx frontend/src/blockchain/deployTransaction.test.ts).
 * Fake EIP-1193 providers; no real network, no key, no broadcast.
 */
import { sendDeployTransaction, validateDeploymentBytecode, DeployError } from "./deployTransaction";
import type { Eip1193Provider } from "./walletTypes";

function assert(cond: boolean, msg: string) {
  if (!cond) throw new Error(msg);
}

const SENDER = "0x1111111111111111111111111111111111111111";
const BYTECODE = "0x60016000";

function makeProvider(handlers: Record<string, (args: any) => Promise<unknown>>): Eip1193Provider {
  return {
    request: async ({ method, params }) => {
      const h = handlers[method];
      if (!h) throw new Error(`no handler for ${method}`);
      return h(params);
    },
  };
}

async function expectDeployError(fn: () => Promise<unknown>, code?: number): Promise<DeployError> {
  try {
    await fn();
  } catch (e) {
    assert(e instanceof DeployError, "expected DeployError");
    if (code !== undefined) assert((e as DeployError).code === code, `expected code ${code}`);
    return e as DeployError;
  }
  throw new Error("expected rejection");
}

async function run() {
  // Invalid bytecode rejected before any send.
  let threw = false;
  try {
    validateDeploymentBytecode("0xzz");
  } catch (e) {
    threw = e instanceof DeployError;
  }
  assert(threw, "invalid bytecode rejected");

  // Missing provider.
  await expectDeployError(() => sendDeployTransaction(null, { bytecode: BYTECODE, chainId: 11155111 }));

  // Wrong network.
  await expectDeployError(() =>
    sendDeployTransaction(makeProvider({ eth_chainId: async () => "0x1" }), { bytecode: BYTECODE, chainId: 11155111 }),
  );

  // User cancellation (4001).
  await expectDeployError(
    () =>
      sendDeployTransaction(
        makeProvider({
          eth_chainId: async () => "0xaa36a7",
          eth_requestAccounts: async () => [SENDER],
          eth_sendTransaction: async () => {
            throw { code: 4001, message: "User rejected" };
          },
        }),
        { bytecode: BYTECODE, chainId: 11155111 },
      ),
    4001,
  );

  // Reverted deployment.
  await expectDeployError(() =>
    sendDeployTransaction(
      makeProvider({
        eth_chainId: async () => "0xaa36a7",
        eth_requestAccounts: async () => [SENDER],
        eth_sendTransaction: async () => "0xdead",
        eth_getTransactionReceipt: async () => ({ blockNumber: "0x1", status: "0x0", transactionHash: "0xdead" }),
      }),
      { bytecode: BYTECODE, chainId: 11155111, timeoutMs: 1000, intervalMs: 1 },
    ),
  );

  // Wrong deployer rejected.
  await expectDeployError(() =>
    sendDeployTransaction(
      makeProvider({
        eth_chainId: async () => "0xaa36a7",
        eth_requestAccounts: async () => [SENDER],
        eth_sendTransaction: async () => "0xfeed",
      }),
      { bytecode: BYTECODE, chainId: 11155111, expectedDeployer: "0x9999999999999999999999999999999999999999" },
    ),
  );

  // Success returns the new contract address.
  const result = await sendDeployTransaction(
    makeProvider({
      eth_chainId: async () => "0xaa36a7",
      eth_requestAccounts: async () => [SENDER],
      eth_sendTransaction: async () => "0xfeed",
      eth_getTransactionReceipt: async () => ({
        blockNumber: "0x2",
        status: "0x1",
        transactionHash: "0xfeed",
        contractAddress: "0x2222222222222222222222222222222222222222",
      }),
    }),
    { bytecode: BYTECODE, chainId: 11155111, timeoutMs: 1000, intervalMs: 1 },
  );
  assert(result.contractAddress === "0x2222222222222222222222222222222222222222", "contract address");
  assert(result.txHash === "0xfeed", "tx hash");

  console.log("deployTransaction tests: OK");
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});