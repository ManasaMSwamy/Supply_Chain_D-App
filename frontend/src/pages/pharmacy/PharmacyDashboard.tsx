import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import MedicineAnalytics from "../../components/MedicineAnalytics";
import {
  PackageCheck,
  QrCode,
  AlertOctagon,
  ThermometerSnowflake,
  ActivitySquare,
  ClipboardList,
  Sparkles,
  AlertTriangle,
  RefreshCw,
  Search,
  CheckCircle,
  XCircle,
  HeartPulse,
  Workflow,
  Play,
  Bot,
  Check,
  MapPin,
  Thermometer,
  Activity,
  BarChart3
} from "lucide-react";
import MedicineAssistant from "../../components/MedicineAssistant";

export default function PharmacyDashboard({ p, sidebarHeader, contentRenderer }: { p: any; sidebarHeader: React.ReactNode; contentRenderer: (tab: string) => React.ReactNode }) {
  const [activeSubTab, setActiveSubTab] = useState<string>("stock");
  // QR Verifier state
  const [qrInput, setQrInput] = useState("");
  const [qrLoading, setQrLoading] = useState(false);
  const [qrResult, setQrResult] = useState<any>(null);
  const [qrError, setQrError] = useState<string | null>(null);

  // Receive consignment state
  const [receiveLoading, setReceiveLoading] = useState<{ [key: string]: boolean }>({});

  // Thermal storage state
  const [storageData, setStorageData] = useState<Record<string, any>>({});
  const [storageLoading, setStorageLoading] = useState(false);

  // Dispensing state
  const [dispenseForm, setDispenseForm] = useState({ batch_id: "", amount: 1 });
  const [dispenseLoading, setDispenseLoading] = useState(false);

  // Reorder state
  const [reorderBatchId, setReorderBatchId] = useState("");
  const [reorderData, setReorderData] = useState<any>(null);
  const [reorderLoading, setReorderLoading] = useState(false);

  // Inline action feedback banners (success/error) — replaces native alert() popups
  const [receiveFeedback, setReceiveFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [dispenseFeedback, setDispenseFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [reorderFeedback, setReorderFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);

  const handleVerify = async () => {
    if (!qrInput.trim()) return;
    setQrLoading(true);
    setQrResult(null);
    setQrError(null);
    try {
      const res = await fetch(`/api/verify/${encodeURIComponent(qrInput.trim())}`);
      if (res.ok) {
        setQrResult(await res.json());
      } else if (res.status === 404) {
        setQrError("Batch not found. Please check the Batch ID or QR code.");
      } else {
        const data = await res.json().catch(() => null);
        setQrError(data?.detail || `Verification failed (HTTP ${res.status}).`);
      }
    } catch {
      setQrError("Network error. Could not reach the verification server.");
    } finally {
      setQrLoading(false);
    }
  };

  const handleQrClear = () => {
    setQrInput("");
    setQrResult(null);
    setQrError(null);
  };

  const handleReceiveLot = async (batchId: string) => {
    setReceiveLoading(prev => ({ ...prev, [batchId]: true }));
    setReceiveFeedback(null);
    try {
      const res = await fetch(`/api/batches/${batchId}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${p.token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ status: "Delivered" })
      });
      if (res.ok) {
        p.fetchBatches?.();
        setReceiveFeedback({ type: "success", message: "Consignment received successfully!" });
      } else {
        const data = await res.json().catch(() => null);
        setReceiveFeedback({ type: "error", message: data?.detail || "Failed to receive consignment." });
      }
    } catch {
      setReceiveFeedback({ type: "error", message: "Network error. Could not reach the server." });
    } finally {
      setReceiveLoading(prev => ({ ...prev, [batchId]: false }));
    }
  };

  const handleDispense = async (e: React.FormEvent) => {
    e.preventDefault();
    setDispenseFeedback(null);
    if (!dispenseForm.batch_id || dispenseForm.amount <= 0) {
      setDispenseFeedback({ type: "error", message: "Please select a batch and enter a valid quantity." });
      return;
    }
    const selectedBatch = (p.batches || []).find((b: any) => b.id === dispenseForm.batch_id);
    if (!selectedBatch) {
      setDispenseFeedback({ type: "error", message: "Batch not found." });
      return;
    }
    if (selectedBatch.quantity < dispenseForm.amount) {
      setDispenseFeedback({ type: "error", message: `Insufficient stock. Only ${selectedBatch.quantity} units available.` });
      return;
    }
    const newQty = selectedBatch.quantity - dispenseForm.amount;
    setDispenseLoading(true);
    try {
      const res = await fetch(`/api/batches/${dispenseForm.batch_id}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${p.token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ quantity: newQty })
      });
      if (res.ok) {
        setDispenseFeedback({ type: "success", message: `Successfully dispensed ${dispenseForm.amount} units! Remaining: ${newQty} units.` });
        setDispenseForm({ batch_id: "", amount: 1 });
        p.fetchBatches?.();
      } else {
        const data = await res.json().catch(() => null);
        setDispenseFeedback({ type: "error", message: data?.detail || "Failed to dispense stock." });
      }
    } catch {
      setDispenseFeedback({ type: "error", message: "Network error. Could not reach the server." });
    } finally {
      setDispenseLoading(false);
    }
  };

  const handleFetchStorage = async (batchId: string) => {
    setStorageLoading(true);
    try {
      const res = await fetch(`/api/telemetry/${batchId}`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setStorageData(prev => ({ ...prev, [batchId]: data }));
      }
    } catch {
      // ignore
    } finally {
      setStorageLoading(false);
    }
  };

  const handleRunReorder = async () => {
    if (!reorderBatchId) return;
    setReorderLoading(true);
    setReorderData(null);
    setReorderFeedback(null);
    try {
      const res = await fetch(`/api/ai/predict/${reorderBatchId}`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setReorderData(await res.json());
      } else {
        const data = await res.json().catch(() => null);
        setReorderFeedback({ type: "error", message: data?.detail || "Failed to run prediction." });
      }
    } catch {
      setReorderFeedback({ type: "error", message: "Network error. Could not reach the server." });
    } finally {
      setReorderLoading(false);
    }
  };

  // Cold Chain Alerts state
  const [ccAlerts, setCcAlerts] = useState<any[]>([]);
  const [ccAlertsLoading, setCcAlertsLoading] = useState(false);
  const [ccAlertsError, setCcAlertsError] = useState<string | null>(null);

  // Cold Chain Monitor state
  const [selectedColdChainBatchId, setSelectedColdChainBatchId] = useState<string>("");
  const [coldChainDetail, setColdChainDetail] = useState<any>(null);
  const [coldChainLoading, setColdChainLoading] = useState(false);
  const [coldChainError, setColdChainError] = useState<string | null>(null);
  const [coldChainSpoilage, setColdChainSpoilage] = useState<any>(null);
  const [coldChainSpoilageLoading, setColdChainSpoilageLoading] = useState(false);
  const [coldChainAlerts, setColdChainAlerts] = useState<any[]>([]);
  const [coldChainAlertsLoading, setColdChainAlertsLoading] = useState(false);

  const fetchCcAlerts = async () => {
    if (!p.token) return;
    setCcAlertsLoading(true);
    setCcAlertsError(null);
    try {
      const res = await fetch("/api/alerts/active", {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setCcAlerts(await res.json());
      } else {
        const err = await res.json().catch(() => ({}));
        setCcAlertsError(err.detail || "Failed to load cold chain alerts.");
      }
    } catch {
      setCcAlertsError("Network error: could not reach alerts API.");
    } finally {
      setCcAlertsLoading(false);
    }
  };

  const handleCcAcknowledge = async (alertId: string) => {
    try {
      const res = await fetch(`/api/alerts/${encodeURIComponent(alertId)}/acknowledge`, {
        method: "PUT",
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setCcAlerts(prev => prev.map(a => a.id === alertId ? { ...a, status: "Acknowledged" } : a));
      }
    } catch {
      // ignore
    }
  };

  const handleCcResolve = async (alertId: string) => {
    try {
      const res = await fetch(`/api/alerts/${encodeURIComponent(alertId)}/resolve`, {
        method: "PUT",
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setCcAlerts(prev => prev.map(a => a.id === alertId ? { ...a, status: "Resolved" } : a));
      }
    } catch {
      // ignore
    }
  };

  const fetchColdChainDetail = async (batchId: string) => {
    setColdChainLoading(true);
    setColdChainError(null);
    setColdChainDetail(null);
    setColdChainSpoilage(null);
    setColdChainAlerts([]);
    try {
      const res = await fetch(`/api/tracking/${encodeURIComponent(batchId)}`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setColdChainDetail(await res.json());
      } else {
        const err = await res.json().catch(() => ({}));
        setColdChainError(err.detail || "Failed to load batch telemetry.");
      }
    } catch {
      setColdChainError("Network error: could not reach tracking API.");
    } finally {
      setColdChainLoading(false);
    }
  };

  const fetchColdChainSpoilage = async (batchId: string) => {
    setColdChainSpoilageLoading(true);
    setColdChainSpoilage(null);
    try {
      const res = await fetch(`/api/batches/${encodeURIComponent(batchId)}/spoilage-prediction`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setColdChainSpoilage(await res.json());
      }
    } catch {
      // ignore
    } finally {
      setColdChainSpoilageLoading(false);
    }
  };

  const fetchColdChainAlerts = async () => {
    setColdChainAlertsLoading(true);
    setColdChainAlerts([]);
    try {
      const res = await fetch("/api/alerts/active", {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        const all = await res.json();
        setColdChainAlerts(all);
      }
    } catch {
      // ignore
    } finally {
      setColdChainAlertsLoading(false);
    }
  };

  useEffect(() => {
    if (p.token && p.user?.role === "Pharmacy" && activeSubTab === "cold_chain_overview") {
      fetchCcAlerts();
    }
  }, [p.token, activeSubTab]);

  const [coldChainOverview, setColdChainOverview] = useState<any[]>([]);
  const [coldChainOverviewLoading, setColdChainOverviewLoading] = useState(false);

  const fetchColdChainOverview = async () => {
    if (!p.token) return;
    setColdChainOverviewLoading(true);
    try {
      const res = await fetch("/api/tracking", {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setColdChainOverview(await res.json());
      }
    } catch {
      // ignore
    } finally {
      setColdChainOverviewLoading(false);
    }
  };

  // Spoilage Prediction state
  const [spoilageData, setSpoilageData] = useState<any>(null);
  const [spoilageLoading, setSpoilageLoading] = useState(false);
  const [spoilageError, setSpoilageError] = useState<string | null>(null);
  const [selectedSpoilageBatch, setSelectedSpoilageBatch] = useState<string>("");

  const fetchSpoilagePrediction = async (batchId: string) => {
    setSpoilageLoading(true);
    setSpoilageError(null);
    try {
      const res = await fetch(`/api/batches/${encodeURIComponent(batchId)}/spoilage-prediction`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setSpoilageData(data);
      } else {
        const err = await res.json().catch(() => ({}));
        setSpoilageError(err.detail || "Failed to load spoilage prediction.");
        setSpoilageData(null);
      }
    } catch {
      setSpoilageError("Failed to load spoilage prediction.");
      setSpoilageData(null);
    } finally {
      setSpoilageLoading(false);
    }
  };

  // Live shelf stock — only batches currently owned by this Pharmacy.
  const stockBatches = (p.batches || []).filter(
    (b: any) => b.current_owner_id === p.user.id
  );

  useEffect(() => {
    if (activeSubTab === "spoilage") {
      if (!selectedSpoilageBatch && stockBatches.length > 0) {
        setSelectedSpoilageBatch(stockBatches[0].id);
      }
      if (selectedSpoilageBatch) {
        fetchSpoilagePrediction(selectedSpoilageBatch);
      }
    }
  }, [activeSubTab, selectedSpoilageBatch]);

  useEffect(() => {
    if (activeSubTab === "cold_chain_overview" && selectedColdChainBatchId) {
      fetchColdChainDetail(selectedColdChainBatchId);
      fetchColdChainSpoilage(selectedColdChainBatchId);
      fetchColdChainAlerts();
    }
  }, [activeSubTab, selectedColdChainBatchId]);

  // Protected route check for Pharmacy role
  if (!p.user || p.user.role !== "Pharmacy") {
    return (
      <div className="p-8 text-center bg-rose-950/20 border border-rose-500/20 rounded-2xl max-w-lg mx-auto my-12 shadow-2xl">
        <AlertTriangle className="w-16 h-16 text-rose-500 mx-auto mb-4 animate-bounce" />
        <h3 className="text-xl font-bold text-white uppercase tracking-wider font-mono">CRITICAL ERROR: Authorization Denied</h3>
        <p className="text-slate-400 text-xs mt-3 leading-relaxed">
          Your current session lacks authorized Pharmacy credentials. Access to medicine shelf databases, dispensing counters, and expiry checks is blocked.
        </p>
      </div>
    );
  }

  const menuItems = [
    { id: "stock", name: "Inventory & Receiving", icon: ClipboardList, color: "text-emerald-400", desc: "Stock, receive consignments and verify" },
    { id: "tracking", name: "Supply Chain Tracking", icon: MapPin, color: "text-cyan-400", desc: "Track batches in transit" },
    { id: "cold_chain_overview", name: "Cold Chain & Alerts", icon: Thermometer, color: "text-blue-400", desc: "Overview, monitor and alerts" },
    { id: "dispensing", name: "Dispensing & Assistant", icon: ActivitySquare, color: "text-emerald-300", desc: "Dispense, reorder and medicine assistant" },
    { id: "spoilage", name: "Spoilage Prediction", icon: AlertOctagon, color: "text-red-400", desc: "AI-driven spoilage risk assessment" },
    { id: "analytics", name: "Medicine Analytics", icon: BarChart3, color: "text-lime-400", desc: "Batch-wise stock, telemetry, expiry & spoilage trends" },
    { id: "redistribution", name: "Redistribution Queue", icon: Workflow, color: "text-rose-400", desc: "Execute accepted AI redistributions" }
  ];

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start w-full bg-[#020b08] p-2 md:p-6 rounded-3xl border border-teal-950/80 shadow-3xl font-sans">
      {/* ==================== 1. DISPENSARY CABINET RAIL (SIDEBAR) ==================== */}
      <div className="xl:col-span-3 flex flex-col gap-4 bg-[#061410] border-2 border-teal-950 p-5 rounded-3xl w-full shadow-2xl relative overflow-hidden">
        {/* Glow decoration */}
        <div className="absolute -top-10 -right-10 w-24 h-24 bg-teal-500/10 rounded-full blur-2xl" />
        
        {sidebarHeader}

        <div className="py-2 border-b border-teal-950/40 flex items-center gap-3">
          <div className="p-2 bg-teal-500/10 rounded-xl border border-teal-500/20">
            <HeartPulse className="w-5 h-5 text-teal-400 animate-pulse" />
          </div>
          <div>
            <span className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block">Dispensary Operator</span>
            <span className="text-white font-extrabold text-xs block tracking-widest font-mono text-teal-400">PHARMA_COUNTER</span>
          </div>
        </div>

        {/* Sidebar Nav Buttons */}
        <nav className="flex flex-col gap-2 mt-4">
          {menuItems.map((item) => {
            const Icon = item.icon;
            const isTabActive = activeSubTab === item.id;
            return (
                  <button
                    key={item.id}
                    id={`sidebar-tab-${item.id}`}
                    onClick={() => {
                      setActiveSubTab(item.id);
                      if (item.id === "tracking") {
                        p.setActiveTab("tracking");
                      } else {
                        p.setActiveTab("pharmacy");
                      }
                    }}
                className={`w-full text-left p-3.5 rounded-2xl text-xs font-bold font-mono uppercase flex flex-col gap-1 transition-all duration-300 border cursor-pointer relative group overflow-hidden ${
                  isTabActive
                    ? "bg-teal-950/40 text-teal-300 border-teal-500/40 shadow-inner"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/40 border-transparent"
                }`}
              >
                {isTabActive && (
                  <motion.div 
                    layoutId="activePharmacyIndicator" 
                    className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-teal-400 to-emerald-600" 
                  />
                )}
                <div className="flex items-center gap-2.5">
                  <Icon className={`w-4 h-4 ${item.color} group-hover:scale-110 transition-transform`} />
                  <span className="tracking-wider">{item.name}</span>
                </div>
                <span className="text-[9px] font-mono text-slate-500 lowercase normal-case pl-6 group-hover:text-slate-400 transition-colors">
                  {item.desc}
                </span>
              </button>
            );
          })}
        </nav>

      </div>

      {/* ==================== 2. APOTHECARY WORKSPACE (CONTENT) ==================== */}
      <div className="xl:col-span-9 bg-[#04110d] border-2 border-teal-950 rounded-3xl relative overflow-hidden shadow-2xl p-4 md:p-6 min-h-[640px] w-full flex flex-col justify-between">
        
        {/* Glow top border */}
        <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-teal-500 via-emerald-500 to-cyan-500" />
        
        <div className="flex-grow space-y-6">
          {/* Main Top Header Bar */}
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center border-b border-teal-950/40 pb-5 gap-3">
            <div>
              <h2 className="text-xl font-mono font-bold text-white tracking-widest uppercase flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-teal-500 animate-ping" />
                {menuItems.find(m => m.id === activeSubTab)?.name}
              </h2>
            </div>
          </div>

          <AnimatePresence mode="wait">
            {activeSubTab === "stock" && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} className="space-y-6">
                <div className="bg-[#04120e] border border-teal-950/40 rounded-2xl p-4"><h3 className="text-xs font-bold text-slate-300 uppercase mb-2 flex items-center gap-1.5"><ClipboardList className="w-4 h-4 text-emerald-400"/> Shelf Stock</h3>
                  {stockBatches.length === 0 ? <div className="p-6 text-center text-xs font-mono text-slate-400">No medicine batches currently assigned to this pharmacy.</div> : <div className="overflow-x-auto"><table className="w-full text-left border-collapse text-xs"><thead><tr className="border-b border-teal-950 text-slate-500 font-mono"><th className="p-3">BATCH</th><th className="p-3">MEDICINE</th><th className="p-3 text-center">QTY</th><th className="p-3">STATUS</th></tr></thead><tbody>{stockBatches.map((b:any)=>(<tr key={b.id} className="border-b border-teal-950/30 text-slate-300"><td className="p-3 font-mono text-teal-400">{b.batch_number}</td><td className="p-3">{b.medicine?.name||"N/A"}</td><td className="p-3 text-center font-mono">{b.quantity}</td><td className="p-3"><span className="text-[10px] font-bold px-2 py-0.5 rounded border border-slate-700 text-slate-300">{b.status}</span></td></tr>))}</tbody></table></div>}
                </div>
                <div className="bg-[#04120e] border border-teal-950 rounded-2xl p-5 space-y-3 font-mono"><h3 className="text-xs font-bold text-slate-300 uppercase flex items-center gap-1.5"><PackageCheck className="w-4 h-4 text-teal-400"/> Receive Consignment</h3><p className="text-xs text-slate-400">Use the receive workflow below to confirm incoming shipments.</p>{receiveFeedback && <div className={`p-3 rounded-xl text-xs border ${receiveFeedback.type==="success"?"bg-emerald-500/10 border-emerald-500/20 text-emerald-400":"bg-rose-500/10 border-rose-500/20 text-rose-400"}`}>{receiveFeedback.message}</div>}<div className="border border-teal-950/25 rounded-2xl p-0">{contentRenderer("pharmacy")}</div></div>
              </motion.div>
            )}

            {activeSubTab === "tracking" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="border border-teal-950/30 rounded-2xl p-0">
                {contentRenderer("tracking")}
              </motion.div>
            )}

            {activeSubTab === "cold_chain_overview" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="space-y-5">
                <div className="bg-[#04120e] border border-teal-950 rounded-2xl p-5 space-y-4 font-mono"><h3 className="text-xs font-bold text-slate-300 uppercase border-b border-teal-950 pb-2 flex items-center gap-1.5"><Thermometer className="w-4 h-4 text-blue-400"/> Cold Chain Monitor</h3><p className="text-[10px] text-slate-500">Select an owned batch to view telemetry and status.</p>
                  <div><label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1">Select Batch</label><select value={selectedColdChainBatchId} onChange={e=>setSelectedColdChainBatchId(e.target.value)} className="w-full p-2.5 bg-slate-950 border border-teal-950/60 text-slate-200 text-xs font-mono rounded-xl focus:outline-none"><option value="">-- Choose batch --</option>{stockBatches.map((b:any)=>(<option key={b.id} value={b.id}>{b.batch_number} — {b.medicine?.name||"Unknown"}</option>))}</select></div>
                  {coldChainLoading && <p className="text-xs text-slate-400 animate-pulse">Loading cold-chain data...</p>}
                  {!coldChainLoading && coldChainError && <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs rounded-xl">{coldChainError}</div>}
                  {!coldChainLoading && coldChainDetail && (()=>{const d=coldChainDetail; const latest=d.latest_telemetry; const sc=d.cold_chain_status==="SAFE"?"text-emerald-400 bg-emerald-500/10 border-emerald-500/20":d.cold_chain_status==="UNSAFE"?"text-rose-400 bg-rose-500/10 border-rose-500/20":"text-amber-400 bg-amber-500/10 border-amber-500/20"; return <div className="grid grid-cols-1 sm:grid-cols-2 gap-3"><div className="bg-slate-950/60 border border-teal-950/40 rounded-xl p-3 space-y-1 text-[10px] font-mono"><span className="text-blue-400 font-bold uppercase">Status</span><div><span className={`px-1.5 py-0.5 rounded border ${sc}`}>{d.cold_chain_status}</span></div><div className="text-slate-400">Violations: <span className={d.violation_count>0?"text-rose-400":"text-emerald-400"}>{d.violation_count}</span></div><div className="text-slate-400">Stage: <span className="text-slate-200">{d.current_stage||"N/A"}</span></div></div><div className="bg-slate-950/60 border border-teal-950/40 rounded-xl p-3 space-y-1 text-[10px] font-mono"><span className="text-blue-400 font-bold uppercase">Latest Telemetry</span><div className="text-slate-400">Temp: <span className="text-slate-200">{latest?.temperature!=null?`${latest.temperature} °C`:"N/A"}</span></div><div className="text-slate-400">Humidity: <span className="text-slate-200">{latest?.humidity!=null?`${latest.humidity} %`:"N/A"}</span></div><div className="text-slate-400">Recorded: <span className="text-slate-200">{latest?.timestamp?new Date(latest.timestamp).toLocaleString():"N/A"}</span></div></div></div>;})()}
                </div>
                <div className="bg-[#04120e] border border-teal-950 rounded-2xl p-5 space-y-4 font-mono"><div className="flex items-center justify-between border-b border-teal-950 pb-2"><h3 className="text-sm font-bold text-slate-200 uppercase">Cold Chain Alerts</h3><button type="button" onClick={fetchCcAlerts} className="p-1.5 bg-slate-900 border border-slate-800 text-slate-400 rounded-lg cursor-pointer" title="Refresh alerts"><RefreshCw className="w-3.5 h-3.5"/></button></div>{ccAlertsLoading && <p className="text-xs text-slate-400 animate-pulse">Loading alerts...</p>}{!ccAlertsLoading && ccAlertsError && <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs rounded-xl">{ccAlertsError}</div>}{!ccAlertsLoading && !ccAlertsError && ccAlerts.length===0 && <div className="text-xs text-slate-500 py-3 text-center bg-slate-950/40 border border-slate-900 rounded-xl">No active cold chain alerts.</div>}{!ccAlertsLoading && !ccAlertsError && ccAlerts.length>0 && <div className="space-y-2 max-h-[400px] overflow-y-auto">{ccAlerts.map((alert:any)=>(<div key={alert.id} className={`p-3 border rounded-xl text-xs font-mono ${alert.severity==="Critical"||alert.severity==="Emergency"?"bg-rose-950/20 border-rose-500/20":"bg-amber-950/20 border-amber-500/20"}`}><div className="flex items-center gap-2 mb-1"><span className="font-bold text-slate-200">{alert.type}</span><span className="text-[9px] text-slate-400">{alert.severity}</span></div><p className="text-[10px] text-slate-400">{alert.message}</p><div className="flex items-center gap-2 mt-2">{alert.status==="Active" && <><button onClick={()=>handleCcAcknowledge(alert.id)} className="px-2 py-1 bg-amber-500/10 text-amber-400 border border-amber-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Acknowledge</button><button onClick={()=>handleCcResolve(alert.id)} className="px-2 py-1 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Resolve</button></>}<span className="text-[9px] text-slate-500">{alert.status}</span></div></div>))}</div>}</div>
              </motion.div>
            )}

            {activeSubTab === "dispensing" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="space-y-5">
                <div className="bg-[#04120e] border border-teal-950 rounded-2xl p-5 space-y-3 font-mono"><h3 className="text-xs font-bold text-slate-300 uppercase border-b border-teal-950 pb-2">Patient Dispensation Counter</h3><p className="text-xs text-slate-400">Log dose usage/dispensing below.</p>{dispenseFeedback && <div className={`p-3 rounded-xl text-xs border ${dispenseFeedback.type==="success"?"bg-emerald-500/10 border-emerald-500/20 text-emerald-400":"bg-rose-500/10 border-rose-500/20 text-rose-400"}`}>{dispenseFeedback.message}</div>}<div className="border border-teal-950/25 rounded-2xl p-0">{contentRenderer("dispensing")}</div></div>
                <div className="bg-[#04120e] border border-teal-950 rounded-2xl p-5 space-y-3 font-mono"><h3 className="text-xs font-bold text-slate-300 uppercase border-b border-teal-950 pb-2 flex items-center gap-1.5"><Sparkles className="w-4 h-4 text-purple-400"/> AI Reorder Estimator</h3><div className="flex flex-wrap items-end gap-3"><div className="flex-1 min-w-[220px]"><label className="text-[9px] text-slate-500 uppercase block mb-1">Select Batch</label><select value={reorderBatchId} onChange={e=>setReorderBatchId(e.target.value)} className="w-full p-2.5 bg-slate-950 border border-teal-950/60 text-slate-200 text-xs rounded-xl"><option value="">-- Select a batch --</option>{stockBatches.map((b:any)=>(<option key={b.id} value={b.id}>{b.batch_number} — {b.medicine?.name||"Unknown"}</option>))}</select></div><button onClick={handleRunReorder} disabled={reorderLoading||!reorderBatchId} className="px-5 py-2.5 bg-purple-500/15 border border-purple-500/30 text-purple-300 font-bold text-[10px] rounded-xl uppercase cursor-pointer disabled:opacity-50">{reorderLoading?"Analyzing...":"Run Prediction"}</button></div>{reorderData && <div className="p-4 bg-purple-950/10 border border-purple-500/20 rounded-xl text-xs space-y-1"><p>Spoilage Probability: <span className="text-slate-200 font-bold">{(reorderData.spoilage_probability*100).toFixed(1)}%</span></p><p>Expiry Risk: <span className="text-slate-200 font-bold">{reorderData.expiry_risk}</span></p><p>Final Decision: <span className="text-slate-200 font-bold">{reorderData.final_decision}</span></p></div>}</div>
                <div className="border border-teal-950/30 rounded-2xl p-0"><MedicineAssistant token={p.token} role="Pharmacy" /></div>
              </motion.div>
            )}

            {activeSubTab === "spoilage" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="bg-[#04120e] border border-teal-950 rounded-2xl p-5 space-y-4 font-mono">
                <h3 className="text-xs font-bold text-slate-300 uppercase border-b border-teal-950 pb-2 flex items-center gap-1.5"><AlertOctagon className="w-4 h-4 text-red-400"/> Spoilage Prediction</h3>
                <p className="text-[10px] text-amber-400 font-mono uppercase tracking-wider">EXPERIMENTAL PREDICTION – NOT CONFIRMED MEDICINE SPOILAGE.</p>
                {!stockBatches.length ? <p className="text-xs text-slate-500">No batches available for spoilage prediction.</p> : <div className="flex flex-wrap items-center gap-2"><span className="text-[10px] text-slate-500 uppercase font-bold">Select Batch:</span>{stockBatches.map((b:any)=>(<button key={b.id} onClick={()=>setSelectedSpoilageBatch(b.id)} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${selectedSpoilageBatch===b.id?"bg-red-500/10 border-red-500/30 text-red-400":"bg-slate-950/40 border-slate-900 text-slate-400"}`}>{b.batch_number}</button>))}</div>}
                {spoilageLoading && <p className="text-xs text-slate-400 animate-pulse">Loading spoilage prediction...</p>}
                {!spoilageLoading && spoilageError && <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs rounded-xl">{spoilageError}</div>}
                {!spoilageLoading && !spoilageError && !spoilageData && <p className="text-xs text-slate-500">Select a batch to view spoilage prediction.</p>}
                {!spoilageLoading && spoilageData && (()=>{const data=spoilageData; const sc=data.prediction_status==="HIGH_RISK"?"text-rose-400 bg-rose-500/10 border-rose-500/20":data.prediction_status==="MEDIUM_RISK"?"text-amber-400 bg-amber-500/10 border-amber-500/20":data.prediction_status==="LOW_RISK"?"text-emerald-400 bg-emerald-500/10 border-emerald-500/20":"text-slate-400 bg-slate-500/10 border-slate-500/20"; return <div className="space-y-3"><div className="flex items-center justify-between"><div><span className="text-slate-200 font-bold text-sm">{data.medicine_name}</span><span className="text-slate-500 text-[10px] block">Batch: {data.batch_number}</span></div><span className={`text-[9px] font-bold px-2 py-0.5 rounded-full uppercase border ${sc}`}>{data.prediction_status==="NO_DATA"?"NO DATA":data.prediction_label}</span></div>{data.data_available ? <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs"><div><span className="text-[10px] text-slate-500 uppercase block">Risk Score</span><span className="text-lg font-bold text-slate-100">{data.risk_score!=null?`${data.risk_score}%`:"N/A"}</span></div><div><span className="text-[10px] text-slate-500 uppercase block">Telemetry</span><span className="text-slate-100">{data.total_readings_analyzed} readings</span></div></div> : <p className="text-xs text-slate-400">{data.reason}</p>}{data.data_available && <div className="p-3 bg-slate-950/40 border border-slate-900 rounded-xl"><span className="text-[10px] text-slate-500 uppercase block mb-1">Prediction Explanation</span><p className="text-xs text-slate-300 leading-relaxed">{data.reason}</p></div>}</div>;})()}
              </motion.div>
            )}

            {activeSubTab === "redistribution" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="space-y-4">
                <div className="flex justify-between items-center border-b border-teal-950 pb-3"><h3 className="text-xs font-bold text-slate-300 uppercase flex items-center gap-1.5"><Workflow className="w-4 h-4 text-rose-400"/> Redistribution Queue — Pending Execution</h3><button onClick={()=>p.fetchAiSuggestions?.()} className="text-[10px] text-teal-400 flex items-center gap-1.5 font-mono cursor-pointer"><RefreshCw className="w-3 h-3"/> Refresh</button></div>
                {(!p.aiSuggestions || p.aiSuggestions.filter((s:any)=>s.source_entity_name===p.user?.username && s.status==='Accepted').length===0) ? <div className="p-10 text-center bg-slate-950/40 border border-teal-950/40 rounded-2xl"><p className="text-xs font-mono text-slate-500">No accepted redistributions awaiting execution.</p></div> : <div className="space-y-3">{p.aiSuggestions.filter((s:any)=>s.source_entity_name===p.user?.username && s.status==='Accepted').map((sug:any)=>(<div key={sug.id} className="p-4 bg-slate-950/60 border border-teal-900/30 rounded-xl flex items-center justify-between gap-4"><div className="space-y-1 text-xs font-mono"><span className="text-slate-200 font-bold block">{sug.medicine_name} · {sug.batch_number}</span><span className="text-slate-400 block">Transfer <span className="text-teal-400">{sug.suggested_quantity}</span> units → <span className="text-cyan-400">{sug.target_entity_name}</span></span></div><button onClick={()=>p.handleExecuteRedistribution?.(sug.id)} className="px-4 py-2 bg-teal-600 hover:bg-teal-500 text-white rounded-lg text-[10px] font-bold uppercase cursor-pointer">Execute</button></div>))}</div>}
              </motion.div>
            )}

            {activeSubTab === "analytics" && (
              <motion.div
                key="analytics"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="bg-slate-950/40 border border-teal-900/60 rounded-2xl p-4"
              >
                <MedicineAnalytics token={p.token} role={p.user?.role} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Technical Footer */}
        <div className="mt-8 pt-4 border-t border-teal-950 flex flex-col sm:flex-row justify-between items-center gap-3 text-[10px] font-mono text-slate-500">
          <span className="flex items-center gap-1">Counter Operator ID: <span className="text-slate-300">{p.user?.id}</span></span>
        </div>

      </div>
    </div>
  );
}
