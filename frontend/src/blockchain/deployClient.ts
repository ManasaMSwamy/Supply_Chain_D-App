/**
 * Stage 17: client helpers for the MetaMask deployment interface.
 * Fetches validated deployment data from the backend and independently verifies
 * the deployment receipt. Never handles a private key; the wallet signs.
 */
import type { ChainMethod } from "./abiEncoder";

export interface DeployArtifact {
  contract_name: string;
  chain_id: number;
  constructor_args: unknown[];
  deployment_data: string;
  bytecode_length: number;
  abi: Array<{ type: string; name?: string; inputs?: Array<{ type: string }> }>;
  deployer: string | null;
  deployer_configured: boolean;
  broadcast: boolean;
}

export interface VerifiedDeployment {
  verified: boolean;
  tx_hash: string;
  contract_address: string;
  deployed_bytecode_length: number;
  from: string;
  chain_id: number;
  block_number: string;
}

export async function fetchDeployArtifact(token: string): Promise<DeployArtifact> {
  const res = await fetch("/api/chain/deploy-prepare", {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.detail || "Could not load deployment data.");
  return data as DeployArtifact;
}

export async function verifyDeployment(token: string, txHash: string): Promise<VerifiedDeployment> {
  const res = await fetch("/api/chain/verify-deployment", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ tx_hash: txHash }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.detail || "Deployment verification failed.");
  return data as VerifiedDeployment;
}

export type { ChainMethod };