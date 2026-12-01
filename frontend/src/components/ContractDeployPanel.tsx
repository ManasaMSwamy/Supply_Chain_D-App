import React, { useEffect, useState } from "react";
import { Rocket, ShieldCheck, AlertTriangle, CheckCircle2, Loader2, ExternalLink } from "lucide-react";
import { fetchDeployArtifact, verifyDeployment, type DeployArtifact, type VerifiedDeployment } from "../blockchain/deployClient";
import { sendDeployTransaction, type DeployStatus } from "../blockchain/deployTransaction";
import { getInjectedProvider } from "../blockchain/walletProvider";
import { shortenAddress } from "../blockchain/sepoliaConfig";

interface ContractDeployPanelProps {
  token: string;
}

/**
 * Disposable Sepolia deployment interface (Stage 17). Shows a clear preview and
 * requires explicit confirmation before the MetaMask deployer signs. The backend
 * independently verifies the deployment receipt before VERIFIED is shown.
 */
export default function ContractDeployPanel({ token }: ContractDeployPanelProps) {
  const [artifact, setArtifact] = useState<DeployArtifact | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [status, setStatus] = useState<DeployStatus | "IDLE">("IDLE");
  const [txHash, setTxHash] = useState<string | null>(null);
  const [verified, setVerified] = useState<VerifiedDeployment | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    fetchDeployArtifact(token)
      .then((a) => active && setArtifact(a))
      .catch((e) => active && setError((e as Error).message));
    return () => {
      active = false;
    };
  }, [token]);

  const handleDeploy = async () => {
    const provider = getInjectedProvider();
    if (!provider) {
      setError("No Ethereum wallet detected. Install MetaMask or open this page in your wallet's browser.");
      return;
    }
    if (!artifact) return;
    setBusy(true);
    setError(null);
    setVerified(null);
    try {
      const result = await sendDeployTransaction(
        provider,
        {
          bytecode: artifact.deployment_data,
          chainId: artifact.chain_id,
          expectedDeployer: artifact.deployer ?? undefined,
        },
        (s, detail) => {
          setStatus(s);
          if (detail && s !== "CONFIRMED") setTxHash(detail);
        },
      );
      setTxHash(result.txHash);
      setStatus("CONFIRMED");
      const v = await verifyDeployment(token, result.txHash);
      setVerified(v);
    } catch (e) {
      setError((e as Error).message || "Deployment failed.");
      setStatus("FAILED");
    } finally {
      setBusy(false);
    }
  };

  const canDeploy = Boolean(artifact && confirmed && !busy);

  return (
    <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4" id="contract-deploy-panel">
      <div className="flex items-center gap-2 pb-2 border-b border-slate-900/40">
        <Rocket className="w-4 h-4 text-teal-400" />
        <h4 className="text-xs font-mono text-teal-400 font-bold uppercase tracking-wider">Deploy Disposable Test Contract (Sepolia)</h4>
      </div>

      <p className="text-[11px] text-slate-400 leading-relaxed">
        Deploys a fresh SupplyChain test contract using your MetaMask account. This is a disposable test contract only.
        You must explicitly confirm before the wallet opens.
      </p>

      {artifact ? (
        <div className="space-y-1 bg-slate-950/80 border border-slate-800/80 rounded-lg px-3 py-2 text-[10px] font-mono text-slate-400">
          <div className="flex justify-between gap-3"><span className="text-slate-600">contract</span><span className="text-slate-300">{artifact.contract_name}</span></div>
          <div className="flex justify-between gap-3"><span className="text-slate-600">chain</span><span className="text-slate-300">{artifact.chain_id} (Sepolia)</span></div>
          <div className="flex justify-between gap-3"><span className="text-slate-600">deployer</span><span className="text-slate-300">{artifact.deployer ? shortenAddress(artifact.deployer) : "not configured"}</span></div>
          <div className="flex justify-between gap-3"><span className="text-slate-600">constructor args</span><span className="text-slate-300">none</span></div>
          <div className="flex justify-between gap-3"><span className="text-slate-600">bytecode</span><span className="text-slate-300">{artifact.bytecode_length} hex chars</span></div>
          <div className="flex justify-between gap-3"><span className="text-slate-600">broadcast</span><span className="text-slate-300">{String(artifact.broadcast)}</span></div>
        </div>
      ) : (
        <div className="text-[11px] text-slate-500 font-mono">Loading deployment data…</div>
      )}

      {artifact && (
        <label className="flex items-start gap-2 text-[11px] text-amber-300">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
            disabled={busy}
            className="mt-0.5"
          />
          <span>I understand this deploys a disposable test contract on Sepolia and will open MetaMask for approval.</span>
        </label>
      )}

      <button
        onClick={handleDeploy}
        disabled={!canDeploy}
        className="px-4 py-2.5 bg-teal-600 hover:bg-teal-500 text-slate-950 font-bold rounded-xl text-xs transition-all cursor-pointer disabled:opacity-50"
        id="deploy-confirm-btn"
      >
        {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin inline" /> : <Rocket className="w-3.5 h-3.5 inline" />}
        {" "}Deploy on Sepolia
      </button>

      {status !== "IDLE" && (
        <div className="flex items-center gap-2 text-xs font-mono text-slate-300">
          {status === "CONFIRMED" ? <CheckCircle2 className="w-4 h-4 text-emerald-400" /> : busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
          <span>Status: {status}</span>
          {txHash && (
            <a href={`https://sepolia.etherscan.io/tx/${txHash}`} target="_blank" rel="noreferrer" className="ml-auto inline-flex items-center gap-1 text-teal-400 hover:text-teal-300">
              {shortenAddress(txHash, 8)} <ExternalLink className="w-3 h-3" />
            </a>
          )}
        </div>
      )}

      {verified && (
        <div className="flex items-start gap-2 p-3 bg-emerald-950/20 border border-emerald-500/30 rounded-xl text-emerald-300 text-xs">
          <ShieldCheck className="w-4 h-4 mt-0.5 shrink-0" />
          <span>
            VERIFIED contract {shortenAddress(verified.contract_address)} · deployed bytecode {verified.deployed_bytecode_length} hex chars · chain {verified.chain_id}
          </span>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 p-3 bg-rose-950/20 border border-rose-500/30 rounded-xl text-rose-300 text-xs">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}