import React, { useEffect, useState } from "react";
import { Wallet, ShieldCheck, CheckCircle2, AlertTriangle, Loader2 } from "lucide-react";
import { getInjectedProvider } from "../blockchain/walletProvider";
import { connectWallet, ensureSepolia, subscribeWallet } from "../blockchain/walletConnection";
import { normalizeWalletError } from "../blockchain/walletErrors";
import { isSepoliaChainId, shortenAddress } from "../blockchain/sepoliaConfig";

interface WalletOwnershipProps {
  token: string;
}

type Phase = "idle" | "connecting" | "signing" | "verifying" | "verified" | "error";

/**
 * Manufacturer wallet connection + signature-based ownership verification.
 * The wallet address is never trusted from the client: the backend issues a
 * single-use challenge and verifies the recovered signer (Stage 2). Stage 13
 * adds Sepolia network enforcement via the injected EIP-1193 provider.
 */
export default function WalletOwnership({ token }: WalletOwnershipProps) {
  const [address, setAddress] = useState<string | null>(null);
  const [chainId, setChainId] = useState<number | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [verified, setVerified] = useState(false);

  useEffect(() => {
    const provider = getInjectedProvider();
    if (!provider) return;
    const unsubscribe = subscribeWallet(provider, {
      onAccountsChanged: (accounts) => {
        setAddress(accounts[0] ?? null);
        setVerified(false);
      },
      onChainChanged: (id) => setChainId(id),
    });
    return unsubscribe;
  }, []);

  const handleConnect = async () => {
    setError(null);
    const provider = getInjectedProvider();
    if (!provider) {
      setError(normalizeWalletError({ code: 4001 }).message);
      setPhase("error");
      return;
    }
    setPhase("connecting");
    try {
      const connection = await connectWallet(provider);
      setAddress(connection.address);
      setChainId(connection.chainId);
      setPhase("idle");
    } catch (e) {
      setError(normalizeWalletError(e).message);
      setPhase("error");
    }
  };

  const handleSwitchNetwork = async () => {
    setError(null);
    const provider = getInjectedProvider();
    if (!provider) return;
    try {
      const id = await ensureSepolia(provider);
      setChainId(id);
    } catch (e) {
      setError(normalizeWalletError(e).message);
      setPhase("error");
    }
  };

  const handleVerify = async () => {
    const provider = getInjectedProvider();
    if (!provider || !address) {
      setError("Connect a wallet first.");
      setPhase("error");
      return;
    }
    if (!isSepoliaChainId(chainId)) {
      setError("Switch your wallet to the Sepolia network before verifying.");
      setPhase("error");
      return;
    }
    setError(null);
    setVerified(false);
    setPhase("signing");
    try {
      const nonceRes = await fetch("/api/wallet/nonce", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ address }),
      });
      if (!nonceRes.ok) {
        const detail = await nonceRes.json().catch(() => ({}));
        throw new Error(detail?.detail || "Could not start wallet verification.");
      }
      const { nonce, message } = await nonceRes.json();

      const signature = await provider.request({
        method: "personal_sign",
        params: [message, address],
      });

      setPhase("verifying");
      const verifyRes = await fetch("/api/wallet/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ address, nonce, signature }),
      });
      const data = await verifyRes.json().catch(() => ({}));
      if (!verifyRes.ok) {
        throw new Error(data?.detail || "Wallet verification failed.");
      }
      // Only trust an explicit VERIFIED status from the backend.
      if (data?.status === "VERIFIED") {
        setVerified(true);
        setPhase("verified");
      } else {
        setVerified(false);
        setPhase("error");
        setError(data?.detail || "Wallet was not verified.");
      }
    } catch (e) {
      setError(normalizeWalletError(e).message);
      setPhase("error");
    }
  };

  const busy = phase === "connecting" || phase === "signing" || phase === "verifying";
  const onSepolia = isSepoliaChainId(chainId);

  return (
    <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4" id="wallet-ownership-panel">
      <div className="flex items-center gap-2 pb-2 border-b border-slate-900/40">
        <Wallet className="w-4 h-4 text-teal-400" />
        <h4 className="text-xs font-mono text-teal-400 font-bold uppercase tracking-wider">Manufacturer Wallet Ownership</h4>
      </div>

      <p className="text-[11px] text-slate-400 leading-relaxed">
        Connect your wallet and sign a one-time message to prove ownership. This address is required before registering
        medicines or batches on Sepolia.
      </p>

      <div className="flex flex-col sm:flex-row gap-3">
        <button
          onClick={handleConnect}
          disabled={busy}
          className="px-4 py-2.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-teal-300 rounded-xl text-xs font-semibold transition-all cursor-pointer disabled:opacity-50"
          id="wallet-connect-btn"
        >
          {phase === "connecting" ? <Loader2 className="w-3.5 h-3.5 animate-spin inline" /> : <Wallet className="w-3.5 h-3.5 inline" />}
          {" "}{address ? "Reconnect Wallet" : "Connect Wallet"}
        </button>

        <button
          onClick={handleVerify}
          disabled={!address || busy}
          className="px-4 py-2.5 bg-teal-600 hover:bg-teal-500 text-slate-950 font-bold rounded-xl text-xs transition-all cursor-pointer disabled:opacity-50"
          id="wallet-verify-btn"
        >
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin inline" /> : <ShieldCheck className="w-3.5 h-3.5 inline" />}
          {" "}Verify Ownership
        </button>
      </div>

      {address && (
        <div className="text-[10px] font-mono text-slate-400 break-all select-all bg-slate-950/80 border border-slate-800/80 rounded-lg px-3 py-2">
          {address}
          {chainId ? <span className="text-slate-600"> · chain {chainId}</span> : null}
        </div>
      )}

      {address && !onSepolia && (
        <div className="flex flex-col sm:flex-row sm:items-center gap-2 p-3 bg-amber-950/20 border border-amber-500/30 rounded-xl text-amber-300 text-xs">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Not on Sepolia. Switch networks to continue.</span>
          </div>
          <button
            onClick={handleSwitchNetwork}
            className="px-3 py-1.5 bg-amber-600 hover:bg-amber-500 text-slate-950 font-bold rounded-lg text-[11px] transition-all cursor-pointer"
            id="wallet-switch-network-btn"
          >
            Switch to Sepolia
          </button>
        </div>
      )}

      {verified && phase === "verified" && (
        <div className="flex items-center gap-2 p-3 bg-emerald-950/20 border border-emerald-500/30 rounded-xl text-emerald-300 text-xs">
          <CheckCircle2 className="w-4 h-4" />
          <span>Wallet ownership VERIFIED ({shortenAddress(address)}).</span>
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