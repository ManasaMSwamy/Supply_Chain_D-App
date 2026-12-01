import React, { useState } from "react";
import { FileSignature, ShieldCheck, AlertTriangle, CheckCircle2, Loader2, ExternalLink } from "lucide-react";
import type { ChainMethod } from "../blockchain/abiEncoder";
import { METHOD_SIGNATURES } from "../blockchain/abiEncoder";
import {
  prepareOperation,
  signAndSubmit,
  type OpLifecycle,
  type PreparedOperation,
} from "../blockchain/transactionExecutor";
import { shortenAddress } from "../blockchain/sepoliaConfig";
import { getInjectedProvider } from "../blockchain/walletProvider";

interface BlockchainActionPanelProps {
  token: string;
}

interface FieldSpec {
  key: string;
  label: string;
  kind: "string" | "uint" | "address";
}

const FIELDS: Record<ChainMethod, FieldSpec[]> = {
  registerMedicine: [
    { key: "code", label: "Medicine Code", kind: "string" },
    { key: "name", label: "Name", kind: "string" },
    { key: "description", label: "Description", kind: "string" },
  ],
  storeBatch: [
    { key: "id", label: "Batch ID", kind: "string" },
    { key: "batchNumber", label: "Batch Number", kind: "string" },
    { key: "medicineCode", label: "Medicine Code", kind: "string" },
    { key: "quantity", label: "Quantity", kind: "uint" },
    { key: "qrCodeValue", label: "QR Code Value", kind: "string" },
    { key: "ipfsHash", label: "IPFS Hash", kind: "string" },
  ],
  transferOwnership: [
    { key: "batchId", label: "Batch ID", kind: "string" },
    { key: "newOwner", label: "New Owner Address", kind: "address" },
  ],
};

const STATUS_STYLES: Record<OpLifecycle, string> = {
  CREATED: "text-slate-300",
  AWAITING_WALLET_SIGNATURE: "text-amber-300",
  SUBMITTED: "text-sky-300",
  PENDING_CONFIRMATION: "text-indigo-300",
  CONFIRMED: "text-emerald-300",
  FAILED: "text-rose-300",
};

/**
 * Manufacturer transaction panel (Stage 14). Builds a transaction, shows a
 * preview, then asks the manufacturer to approve it explicitly in MetaMask. The
 * backend independently verifies the receipt before CONFIRMED is shown.
 */
export default function BlockchainActionPanel({ token }: BlockchainActionPanelProps) {
  const [method, setMethod] = useState<ChainMethod>("storeBatch");
  const [values, setValues] = useState<Record<string, string>>({});
  const [prepared, setPrepared] = useState<PreparedOperation | null>(null);
  const [status, setStatus] = useState<OpLifecycle>("CREATED");
  const [txHash, setTxHash] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const resetResult = () => {
    setPrepared(null);
    setStatus("CREATED");
    setTxHash(null);
    setError(null);
  };

  const handleMethodChange = (m: ChainMethod) => {
    setMethod(m);
    setValues({});
    resetResult();
  };

  const buildArgs = (): unknown[] => {
    return FIELDS[method].map((f) => {
      const raw = values[f.key] ?? "";
      if (f.kind === "uint") return Number(raw);
      return raw;
    });
  };

  const handlePreview = async () => {
    setError(null);
    setBusy(true);
    try {
      const p = await prepareOperation(token, method, buildArgs());
      setPrepared(p);
      setStatus("CREATED");
    } catch (e) {
      setError((e as Error).message || "Could not prepare the transaction.");
    } finally {
      setBusy(false);
    }
  };

  const handleSign = async () => {
    if (!prepared) return;
    if (!getInjectedProvider()) {
      setError("No Ethereum wallet detected. Install MetaMask or open this page in your wallet's browser.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await signAndSubmit(token, prepared, getInjectedProvider(), (s, detail) => {
        setStatus(s);
        if (detail) setTxHash(detail);
      });
      setTxHash(result.txHash);
      setStatus("CONFIRMED");
    } catch (e) {
      setError((e as Error).message || "Transaction failed.");
      setStatus("FAILED");
    } finally {
      setBusy(false);
    }
  };

  const inputFor = (f: FieldSpec) => (
    <label key={f.key} className="block">
      <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500">{f.label}</span>
      <input
        type={f.kind === "uint" ? "number" : "text"}
        value={values[f.key] ?? ""}
        onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
        disabled={busy}
        className="mt-1 w-full bg-slate-950/80 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 font-mono focus:border-teal-500 focus:outline-none disabled:opacity-50"
      />
    </label>
  );

  return (
    <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4" id="blockchain-action-panel">
      <div className="flex items-center gap-2 pb-2 border-b border-slate-900/40">
        <FileSignature className="w-4 h-4 text-teal-400" />
        <h4 className="text-xs font-mono text-teal-400 font-bold uppercase tracking-wider">Blockchain Transaction (Sepolia)</h4>
      </div>

      <p className="text-[11px] text-slate-400 leading-relaxed">
        Build a transaction, review the details, then approve it explicitly in MetaMask. The backend verifies the receipt
        before the record is marked confirmed.
      </p>

      <label className="block">
        <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500">Method</span>
        <select
          value={method}
          onChange={(e) => handleMethodChange(e.target.value as ChainMethod)}
          disabled={busy}
          className="mt-1 w-full bg-slate-950/80 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 font-mono focus:border-teal-500 focus:outline-none disabled:opacity-50"
        >
          {(Object.keys(METHOD_SIGNATURES) as ChainMethod[]).map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
      </label>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">{FIELDS[method].map(inputFor)}</div>

      {!prepared && (
        <button
          onClick={handlePreview}
          disabled={busy}
          className="px-4 py-2.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-teal-300 rounded-xl text-xs font-semibold transition-all cursor-pointer disabled:opacity-50"
          id="tx-preview-btn"
        >
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin inline" /> : <FileSignature className="w-3.5 h-3.5 inline" />}
          {" "}Preview Transaction
        </button>
      )}

      {prepared && (
        <div className="space-y-2 bg-slate-950/80 border border-slate-800/80 rounded-lg px-3 py-2 text-[10px] font-mono text-slate-400">
          <div className="flex justify-between gap-3">
            <span className="text-slate-600">method</span>
            <span className="text-slate-300">{prepared.methodSignature}</span>
          </div>
          <div className="flex justify-between gap-3">
            <span className="text-slate-600">contract</span>
            <span className="text-slate-300">{shortenAddress(prepared.contractAddress)}</span>
          </div>
          <div className="flex justify-between gap-3">
            <span className="text-slate-600">chain</span>
            <span className="text-slate-300">{prepared.chainId}</span>
          </div>
          <div className="break-all text-slate-500">
            <span className="text-slate-600">calldata </span>
            {prepared.calldata}
          </div>
        </div>
      )}

      {prepared && status !== "CONFIRMED" && (
        <button
          onClick={handleSign}
          disabled={busy}
          className="px-4 py-2.5 bg-teal-600 hover:bg-teal-500 text-slate-950 font-bold rounded-xl text-xs transition-all cursor-pointer disabled:opacity-50"
          id="tx-sign-btn"
        >
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin inline" /> : <ShieldCheck className="w-3.5 h-3.5 inline" />}
          {" "}Approve in MetaMask
        </button>
      )}

      {prepared && (
        <div className={`flex items-center gap-2 text-xs font-mono ${STATUS_STYLES[status]}`}>
          {status === "CONFIRMED" ? <CheckCircle2 className="w-4 h-4" /> : busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
          <span>Status: {status}</span>
          {txHash && status !== "FAILED" && (
            <a
              href={`https://sepolia.etherscan.io/tx/${txHash}`}
              target="_blank"
              rel="noreferrer"
              className="ml-auto inline-flex items-center gap-1 text-teal-400 hover:text-teal-300"
            >
              {shortenAddress(txHash, 8)} <ExternalLink className="w-3 h-3" />
            </a>
          )}
        </div>
      )}

      {status === "FAILED" && prepared && (
        <button
          onClick={resetResult}
          className="px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white font-bold rounded-xl text-xs transition-all cursor-pointer"
          id="tx-retry-btn"
        >
          Retry
        </button>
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