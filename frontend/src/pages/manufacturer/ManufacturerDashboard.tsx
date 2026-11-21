import ManufacturerSpoilageSection from "./ManufacturerSpoilageSection";
import React, { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "motion/react";
import * as QRCode from "qrcode";
import MedicineAnalytics from "../../components/MedicineAnalytics";
import {
  Cpu,
  PlusCircle,
  QrCode,
  Radio,
  FileCheck,
  Send,
  Package,
  History,
  TrendingUp,
  Sliders,
  Sparkles,
  Layers,
  AlertTriangle,
  RefreshCw,
  Gauge,
  Thermometer,
  Wrench,
  Activity,
  CheckCircle2,
  Download,
  Printer,
  X,
  Lock,
  FileText,
  Check,
  MapPin,
  Link2
} from "lucide-react";

function LocalBatchQR({ payload, onReady, onError, size = 300 }: { payload: string; onReady?: (dataUrl: string) => void; onError?: (message: string) => void; size?: number }) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const readyRef = useRef(onReady);
  const errorRef = useRef(onError);
  readyRef.current = onReady;
  errorRef.current = onError;
  const [qrError, setQrError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    setQrError(null);
    if (!payload || !canvasRef.current) return;
    QRCode.toCanvas(canvasRef.current, payload, { width: size, margin: 2, errorCorrectionLevel: "M" })
      .then(() => {
        if (cancelled) return;
        try {
          const dataUrl = canvasRef.current?.toDataURL("image/png") ?? "";
          if (dataUrl) readyRef.current?.(dataUrl);
        } catch {
          /* data URL unavailable; canvas still displays the code */
        }
      })
      .catch(() => {
        if (cancelled) return;
        const message = "Could not generate QR code locally.";
        setQrError(message);
        errorRef.current?.(message);
      });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [payload, size]);
  if (qrError) {
    return <p className="text-xs font-mono text-rose-400 py-2">{qrError}</p>;
  }
  return <canvas ref={canvasRef} className="w-36 h-36" aria-label="Batch QR Code" />;
}

export default function ManufacturerDashboard({ p, sidebarHeader, contentRenderer }: { p: any; sidebarHeader: React.ReactNode; contentRenderer: (tab: string) => React.ReactNode }) {
  const [activeSubTab, setActiveSubTab] = useState<string>("manufacture_hub");
  const [iotDeviceForm, setIotDeviceForm] = useState({ device_id: "", device_name: "", device_type: "DHT11", location: "", batch_id: "" });
  const [bindForm, setBindForm] = useState({ device_id: "", batch_id: "" });
  const [bindLoading, setBindLoading] = useState(false);
  const [bindError, setBindError] = useState<string | null>(null);
  const [bindSuccess, setBindSuccess] = useState<string | null>(null);
  const [iotDevices, setIotDevices] = useState<any[]>([]);
  const [iotLoading, setIotLoading] = useState(false);
  const [iotError, setIotError] = useState<string | null>(null);
  const [iotRegError, setIotRegError] = useState<string | null>(null);
  const [iotRegSuccess, setIotRegSuccess] = useState<string | null>(null);
  const [latestTelemetry, setLatestTelemetry] = useState<any>(null);
  const [telemetryFetchError, setTelemetryFetchError] = useState<string | null>(null);
  const [telemetryLoading, setTelemetryLoading] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Batch Telemetry Inspector state
  const [selectedMfrBatchId, setSelectedMfrBatchId] = useState<string>("");
  const [mfrTrackingDetail, setMfrTrackingDetail] = useState<any>(null);
  const [mfrTrackingLoading, setMfrTrackingLoading] = useState(false);
  const [mfrTrackingError, setMfrTrackingError] = useState<string | null>(null);

  const formatRecordedTime = (timestamp?: string | null) => {
    if (!timestamp) return "Time unavailable";
    const date = new Date(timestamp);
    return Number.isNaN(date.getTime()) ? "Time unavailable" : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "medium" });
  };

  const TELEMETRY_FRESHNESS_SECONDS = 120; // DHT11 sends every ~30s; consider stale after 2 minutes

  const getTelemetryFreshness = (): "fresh" | "stale" | "unknown" => {
    if (!latestTelemetry?.timestamp) return "unknown";
    const ts = latestTelemetry.timestamp.endsWith("Z") ? latestTelemetry.timestamp : `${latestTelemetry.timestamp}Z`;
    const readingTime = new Date(ts).getTime();
    if (Number.isNaN(readingTime)) return "unknown";
    const ageSeconds = (Date.now() - readingTime) / 1000;
    return ageSeconds <= TELEMETRY_FRESHNESS_SECONDS ? "fresh" : "stale";
  };

  const telemetryFreshness = getTelemetryFreshness();

  const telemetryLocation = latestTelemetry?.gps_latitude != null && latestTelemetry?.gps_longitude != null
    ? `${Number(latestTelemetry.gps_latitude).toFixed(4)}, ${Number(latestTelemetry.gps_longitude).toFixed(4)}`
    : null;

  // Quality Inspector state
  const [qiAlerts, setQiAlerts] = useState<any[]>([]);
  const [qiAlertsLoading, setQiAlertsLoading] = useState(false);
  const [qiAlertsError, setQiAlertsError] = useState<string | null>(null);
  const [qiRefreshing, setQiRefreshing] = useState(false);

  // Cold Chain Alerts state
  const [ccAlerts, setCcAlerts] = useState<any[]>([]);
  const [ccAlertsLoading, setCcAlertsLoading] = useState(false);
  const [ccAlertsError, setCcAlertsError] = useState<string | null>(null);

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

  useEffect(() => {
    if (p.token && p.user?.role === "Manufacturer" && activeSubTab === "iot_reg") {
      fetchCcAlerts();
    }
  }, [p.token, activeSubTab]);

  const myBatches = p.batches ? p.batches.filter((b: any) => b.manufacturer_id === p.user?.id || b.current_owner_id === p.user?.id) : [];
  const [selectedQRBatchId, setSelectedQRBatchId] = useState<string>("");
  const [generatedQRBatch, setGeneratedQRBatch] = useState<any>(null);
  const [localQrDataUrl, setLocalQrDataUrl] = useState<string>("");
  const [localQrError, setLocalQrError] = useState<string | null>(null);

  useEffect(() => {
    setGeneratedQRBatch(null);
    setLocalQrDataUrl("");
    setLocalQrError(null);
  }, [selectedQRBatchId]);

  useEffect(() => {
    if (!generatedQRBatch) {
      setLocalQrDataUrl("");
      setLocalQrError(null);
    }
  }, [generatedQRBatch]);

  const selectedBatch = myBatches.find((b: any) => b.id === selectedQRBatchId);

  const getQRBatchData = (batch: any) => {
    if (!batch) return { batchId: "", medName: "", manufacturer: "", txHash: "", ipfsCid: "", currentOwner: "" };
    const batchId = batch.batch_number;
    const medName = batch.medicine?.name || "N/A";
    const manufacturer = p.user?.username || "Manufacturer Node";
    const txHash = batch.blockchain_tx_hash || "Not Available";
    const ipfsCid = batch.ipfs_hash || "Not Available";
    const currentOwner = batch.current_owner?.username || p.user?.username || "Manufacturer Node";

    return {
      batchId,
      medName,
      manufacturer,
      txHash,
      ipfsCid,
      currentOwner
    };
  };

  const fetchQiAlerts = async (scopedBatchId?: string | null) => {
    if (!p.token) return;
    setQiAlertsLoading(true);
    setQiAlertsError(null);
    try {
      const res = await fetch("/api/alerts", {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        const data = await res.json();
        // Scope Quality Inspector alerts to the bound manufacturer batch/device
        // so unrelated batches never appear as inspector alerts.
        const scoped = scopedBatchId && Array.isArray(data)
          ? data.filter((a: any) => a.batch_id === scopedBatchId)
          : data;
        setQiAlerts(scoped);
      } else {
        const err = await res.json().catch(() => ({}));
        setQiAlertsError(err.detail || "Failed to load alerts.");
      }
    } catch {
      setQiAlertsError("Network error: could not reach alerts API.");
    } finally {
      setQiAlertsLoading(false);
    }
  };

  const getQiBoundContext = () => {
    if (iotDevices.length === 0) return null;
    return iotDevices.find((d: any) => d.batch_id) ?? iotDevices[0];
  };

  const applyTrackingFallbackTelemetry = (detail: any, batchId: string) => {
    if (!detail) return false;
    const latest = detail.latest_telemetry;
    if (latest && (latest.temperature != null || latest.humidity != null)) {
      setLatestTelemetry({
        id: latest.id ?? null,
        batch_id: detail.batch_id ?? batchId,
        device_id: latest.device_id ?? null,
        temperature: latest.temperature ?? null,
        humidity: latest.humidity ?? null,
        gps_latitude: latest.gps?.latitude ?? latest.gps_latitude ?? null,
        gps_longitude: latest.gps?.longitude ?? latest.gps_longitude ?? null,
        sensor_status: latest.sensor_status ?? null,
        timestamp: latest.timestamp ?? null,
      });
      return true;
    }
    const history = Array.isArray(detail.telemetry_history) ? detail.telemetry_history : [];
    if (history.length > 0) {
      const last = history[history.length - 1];
      setLatestTelemetry({
        id: last.id ?? null,
        batch_id: detail.batch_id ?? batchId,
        device_id: last.device_id ?? null,
        temperature: last.temperature ?? null,
        humidity: last.humidity ?? null,
        gps_latitude: last.gps_latitude ?? null,
        gps_longitude: last.gps_longitude ?? null,
        sensor_status: last.sensor_status ?? null,
        timestamp: last.timestamp ?? null,
      });
      return true;
    }
    return false;
  };

  const fetchQiTelemetryFallback = async (batchId: string) => {
    try {
      const res = await fetch(`/api/tracking/${encodeURIComponent(batchId)}`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (!res.ok) {
        setLatestTelemetry(null);
        return;
      }
      const detail = await res.json();
      const applied = applyTrackingFallbackTelemetry(detail, batchId);
      if (!applied) setLatestTelemetry(null);
    } catch {
      setLatestTelemetry(null);
    }
  };

  const handleQiRefresh = async () => {
    setQiRefreshing(true);
    const bound = getQiBoundContext();
    if (!bound) {
      setTelemetryFetchError("No IoT device registered — register a device to view live quality data.");
      setLatestTelemetry(null);
      await fetchQiAlerts();
    } else {
      await Promise.all([fetchLatestTelemetry(bound.device_id, bound.batch_id), fetchQiAlerts(bound.batch_id)]);
    }
    setQiRefreshing(false);
  };

  const fetchLatestTelemetry = async (deviceId: string, batchId?: string | null) => {
    setTelemetryLoading(true);
    setTelemetryFetchError(null);

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    const abortController = new AbortController();
    abortControllerRef.current = abortController;

    const url = `/api/telemetry/device/${encodeURIComponent(deviceId)}/latest`;
    try {
      const res = await fetch(url, {
        headers: { "Authorization": `Bearer ${p.token}` },
        signal: abortController.signal
      });
      const raw = await res.text();
      let parsed: any = null;
      try { parsed = raw ? JSON.parse(raw) : null; } catch { parsed = null; }
      if (res.ok) {
        setLatestTelemetry(parsed);
      } else if (res.status === 404) {
        // Device has no latest reading: fall back to real tracking/telemetry
        // history for the bound batch (no mocks). Genuine absence -> null.
        if (batchId) {
          await fetchQiTelemetryFallback(batchId);
        } else {
          setLatestTelemetry(null);
        }
      } else if (res.status !== 404) {
        const detail = parsed && (parsed.detail || parsed.message);
        setTelemetryFetchError(typeof detail === "string" ? detail : "Failed to load telemetry.");
        setLatestTelemetry(null);
      }
    } catch (err) {
      if (err instanceof Error && err.name === "AbortError") {
        return;
      }
      console.error("[TELEMETRY] network error", err);
      setTelemetryFetchError("Network error: could not reach telemetry API.");
      setLatestTelemetry(null);
    } finally {
      setTelemetryLoading(false);
    }
  };

  const fetchMfrTrackingDetail = async (batchId: string) => {
    setMfrTrackingLoading(true);
    setMfrTrackingError(null);
    setMfrTrackingDetail(null);
    try {
      const res = await fetch(`/api/tracking/${encodeURIComponent(batchId)}`, {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setMfrTrackingDetail(await res.json());
      } else {
        const err = await res.json().catch(() => ({}));
        setMfrTrackingError(err.detail || "Failed to load batch telemetry.");
      }
    } catch {
      setMfrTrackingError("Network error: could not reach tracking API.");
    } finally {
      setMfrTrackingLoading(false);
    }
  };

  const fetchIotDevices = async () => {
    if (!p.token || !p.user?.id) return;
    setIotLoading(true);
    setIotError(null);
    try {
      const res = await fetch("/api/iot-devices", {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      const raw = await res.text();
      let data: any[] = [];
      try { data = JSON.parse(raw); } catch { data = []; }
      const filtered = Array.isArray(data) ? data.filter((d: any) => d.manufacturer_id === p.user.id) : [];
      if (res.ok) {
        setIotDevices(filtered);
      } else {
        let err: any = {};
        try { err = JSON.parse(raw); } catch { err = {}; }
        setIotError((err && err.detail) || "Failed to load IoT devices.");
      }
    } catch {
      setIotError("Network error: could not reach IoT device API.");
    } finally {
      setIotLoading(false);
    }
  };

  const handleBindDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    setBindError(null);
    setBindSuccess(null);
    if (!bindForm.device_id || !bindForm.batch_id) {
      setBindError("Please select both a device and a batch.");
      return;
    }
    setBindLoading(true);
    const deviceId = bindForm.device_id;
    const batchId = bindForm.batch_id;
    const url = `/api/iot-devices/${encodeURIComponent(deviceId)}/bind-batch?batch_id=${encodeURIComponent(batchId)}`;
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${p.token}`,
          "Content-Type": "application/json"
        }
      });
      const raw = await res.text();
      let parsed: any = {};
      try { parsed = JSON.parse(raw); } catch { parsed = {}; }
      if (res.ok) {
        setBindSuccess(`Device '${deviceId}' bound to batch successfully.`);
        setBindForm({ device_id: "", batch_id: "" });
        await fetchIotDevices();
      } else {
        const detail = Array.isArray(parsed.detail)
          ? parsed.detail.map((d: any) => d.msg || JSON.stringify(d)).join(", ")
          : (parsed.detail || `Bind failed (HTTP ${res.status})`);
        setBindError(typeof detail === "string" ? detail : "Failed to bind device to batch.");
      }
    } catch (err) {
      console.error("[IoT BIND] network error", err);
      setBindError("Network error: could not reach IoT device API.");
    } finally {
      setBindLoading(false);
    }
  };

  useEffect(() => {
    if (p.token && p.user?.role === "Manufacturer") {
      fetchIotDevices();
      fetchQiAlerts();
      p.fetchAiSuggestions?.();
    }
  }, [p.token, p.user?.id]);

  useEffect(() => {
    if (iotDevices.length > 0 && p.user?.role === "Manufacturer") {
      const bound = iotDevices.find((d: any) => d.batch_id) ?? iotDevices[0];
      fetchLatestTelemetry(bound.device_id, bound.batch_id);
      fetchQiAlerts(bound.batch_id ?? undefined);
    }
  }, [iotDevices, p.token]);

  useEffect(() => {
    if (activeSubTab !== "iot_reg") return;
    if (iotDevices.length === 0 || p.user?.role !== "Manufacturer") return;
    const interval = setInterval(() => {
      const bound = iotDevices.find((d: any) => d.batch_id) ?? iotDevices[0];
      if (!bound) return;
      fetchLatestTelemetry(bound.device_id, bound.batch_id);
    }, 15000);
    return () => clearInterval(interval);
  }, [activeSubTab, iotDevices, p.token]);

  const isStep1Completed = !!(p.medicines && p.medicines.length > 0);
  const isStep2Completed = !!(p.batches && p.batches.length > 0);
  const isStep3Completed = iotDevices.length > 0;

  const completedCount = [isStep1Completed, isStep2Completed, isStep3Completed].filter(Boolean).length;
  const progressPercent = Math.round((completedCount / 3) * 100);

  // Protected route check for Manufacturer role
  if (!p.user || p.user.role !== "Manufacturer") {
    return (
      <div className="p-8 text-center bg-rose-950/20 border border-rose-500/20 rounded-2xl max-w-lg mx-auto my-12 shadow-2xl">
        <AlertTriangle className="w-16 h-16 text-rose-500 mx-auto mb-4 animate-bounce" />
        <h3 className="text-xl font-bold text-white uppercase tracking-wider font-mono">CRITICAL ERROR: Authorization Denied</h3>
        <p className="text-slate-400 text-xs mt-3 leading-relaxed">
          Your current session lacks Manufacturer level credentials. Access to physical plant controls, lot initialization, and QR signing portals has been blocked.
        </p>
      </div>
    );
  }

  const menuItems = [
    { id: "manufacture_hub", name: "Production & Lots", icon: Sliders, color: "text-emerald-400", desc: "Register formulas, mint batches, generate QR, view stock" },
    { id: "iot_reg", name: "Cold Chain & Quality", icon: Radio, color: "text-teal-400", desc: "IoT devices, alerts, quality checks, tracking" },
    { id: "redistribution", name: "Redistribution Queue", icon: Sparkles, color: "text-purple-400", desc: "Execute accepted AI redistributions" },
    { id: "spoilage_prediction", name: "Spoilage Prediction & Risk Analysis", icon: TrendingUp, color: "text-rose-400", desc: "Experimental spoilage risk analysis" },
    { id: "analytics", name: "Medicine Analytics", icon: TrendingUp, color: "text-lime-400", desc: "Batch-wise stock, telemetry, expiry & spoilage trends" },
    { id: "history", name: "Ledger & Analytics", icon: History, color: "text-indigo-400", desc: "Blockchain history and supply analytics" }
  ];

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start w-full bg-[#040d0a] p-2 md:p-6 rounded-3xl border border-emerald-950 shadow-3xl">
      
      {/* ==================== 1. INDUSTRIAL OPERATOR CONTROL PANEL (SIDEBAR) ==================== */}
      <div className="xl:col-span-3 flex flex-col gap-4 bg-[#081512] border-2 border-emerald-900/60 p-5 rounded-3xl w-full shadow-2xl relative overflow-hidden">
        {/* Glow decoration */}
        <div className="absolute -bottom-10 -right-10 w-24 h-24 bg-emerald-500/10 rounded-full blur-2xl" />
        
        {sidebarHeader}

        <div className="py-2 border-b border-emerald-900/40 flex items-center gap-3">
          <div className="p-2 bg-emerald-500/10 rounded-xl border border-emerald-500/20">
            <Cpu className="w-5 h-5 text-emerald-400 animate-pulse" />
          </div>
          <div>
            <span className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block">Operator Node</span>
            <span className="text-white font-extrabold text-xs block tracking-widest font-mono text-emerald-400">Plant Operations Command Center</span>
          </div>
        </div>

        {/* Sidebar Nav buttons */}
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
                  if (item.id === "history") p.setActiveTab("explorer");
                  else p.setActiveTab("manufacturer");
                }}
                className={`w-full text-left p-3.5 rounded-2xl text-xs font-bold font-mono uppercase flex flex-col gap-1 transition-all duration-300 border cursor-pointer relative group overflow-hidden ${
                  isTabActive
                    ? "bg-emerald-950/40 text-emerald-300 border-emerald-500/40 shadow-inner"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/40 border-transparent"
                }`}
              >
                {isTabActive && (
                  <motion.div 
                    layoutId="activeManufacturerIndicator" 
                    className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-emerald-400 to-teal-600" 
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

        {/* Technical Plant Footer Info */}
        <div className="mt-4 pt-3 border-t border-emerald-900/40 text-[10px] font-mono text-slate-500 space-y-1.5 bg-slate-950/40 p-3 rounded-2xl">
          <div className="flex justify-between items-center">
            <span className="flex items-center gap-1"><Wrench className="w-3 h-3 text-emerald-500" /> ASSEMBLY PLANT:</span>
            <span className="text-emerald-400 font-bold">PLANT-12-SF</span>
          </div>
          <div className="flex justify-between items-center">
            <span>REGULATORY STANDARD:</span>
            <span className="text-slate-400">ISO 13485 OK</span>
          </div>
        </div>
      </div>

      {/* ==================== 2. INDUSTRIAL ASSEMBLY SPACE (CONTENT) ==================== */}
      <div className="xl:col-span-9 bg-[#05110e] border-2 border-emerald-950 rounded-3xl relative overflow-hidden shadow-2xl p-4 md:p-6 min-h-[640px] w-full flex flex-col justify-between">
        
        {/* Glowing Indicator bar */}
        <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-emerald-500 via-teal-500 to-lime-400" />
        
        <div className="flex-grow space-y-6">
          {/* Main Top Header Bar */}
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center border-b border-emerald-900/40 pb-5 gap-3">
            <div>
              <h2 className="text-xl font-mono font-bold text-white tracking-widest uppercase flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping" />
                {menuItems.find(m => m.id === activeSubTab)?.name}
              </h2>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Authorized Manufacturing Node: <span className="text-emerald-400">FACILITY-SECURE-ECDSA</span>
              </p>
            </div>
            <div className="flex items-center gap-3">
              <span className="px-3 py-1.5 text-[9px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 rounded-lg font-mono font-bold uppercase tracking-wider flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> FDA APPROVED FACILITY
              </span>
            </div>
          </div>

          <AnimatePresence mode="wait">
            {activeSubTab === "manufacture_hub" && (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="space-y-6"
              >
                {/* Plant timeline assembly progress widget */}
                <div className="bg-slate-950/60 p-5 rounded-2xl border border-emerald-950 flex flex-col gap-4">
                  <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <span className="text-[10px] font-mono font-bold text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                      <Layers className="w-4 h-4 text-emerald-400" /> ACTIVE FACTORY ASSEMBLY PIPELINE STATUS
                    </span>
                    <span className="text-xs font-mono text-slate-500">
                      Pipeline Completion: <span className="text-emerald-400 font-bold">{progressPercent}%</span> ({completedCount}/3 Steps)
                    </span>
                  </div>

                  {/* Visual Progress Bar */}
                  <div className="w-full bg-slate-900/60 h-2 rounded-full overflow-hidden border border-emerald-950/40">
                    <div 
                      className="bg-gradient-to-r from-emerald-500 via-teal-500 to-lime-400 h-full transition-all duration-500 ease-out" 
                      style={{ width: `${progressPercent}%` }}
                    />
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs font-mono">
                    {/* STEP 1: FORMULA REGISTRATION */}
                    {isStep1Completed ? (
                      <div className="p-3 bg-emerald-950/20 border-2 border-emerald-500/40 rounded-xl flex items-center justify-between shadow-lg shadow-emerald-900/10 transition-all duration-300">
                        <div>
                          <span className="text-emerald-500 block text-[9px] font-bold">STEP 01: FORMULA REGISTERED</span>
                          <span className="text-emerald-400 font-extrabold flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" /> COMPLETED
                          </span>
                        </div>
                        <span className="text-[9px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded font-mono font-bold">
                          {p.medicines.length} {p.medicines.length === 1 ? "FORMULA" : "FORMULAS"}
                        </span>
                      </div>
                    ) : (
                      <div className="p-3 bg-[#0a1815]/40 border border-emerald-950/60 rounded-xl flex items-center justify-between transition-all duration-300">
                        <div>
                          <span className="text-slate-500 block text-[9px]">STEP 01: FORMULA REGISTER</span>
                          <span className="text-amber-400 font-bold animate-pulse">AWAITING FORMULA</span>
                        </div>
                        <PlusCircle className="w-4 h-4 text-slate-600" />
                      </div>
                    )}

                    {/* STEP 2: BATCH MINTING */}
                    {isStep2Completed ? (
                      <div className="p-3 bg-emerald-950/20 border-2 border-emerald-500/40 rounded-xl flex items-center justify-between shadow-lg shadow-emerald-900/10 transition-all duration-300">
                        <div>
                          <span className="text-emerald-500 block text-[9px] font-bold">STEP 02: BATCH MINTED</span>
                          <span className="text-emerald-400 font-extrabold flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" /> COMPLETED
                          </span>
                        </div>
                        <span className="text-[9px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded font-mono font-bold">
                          {p.batches.length} {p.batches.length === 1 ? "BATCH" : "BATCHES"}
                        </span>
                      </div>
                    ) : (
                      <div className="p-3 bg-[#0a1815]/40 border border-emerald-950/60 rounded-xl flex items-center justify-between transition-all duration-300">
                        <div>
                          <span className="text-slate-500 block text-[9px]">STEP 02: CRYPTO-PROOF SIGN</span>
                          <span className="text-slate-400 font-bold">AWAITING MINT</span>
                        </div>
                        <QrCode className="w-4 h-4 text-slate-600" />
                      </div>
                    )}

                    {/* STEP 3: IOT TRANSDUCER MATCH */}
                    {isStep3Completed ? (
                      <div className="p-3 bg-emerald-950/20 border-2 border-emerald-500/40 rounded-xl flex items-center justify-between shadow-lg shadow-emerald-900/10 transition-all duration-300">
                        <div>
                          <span className="text-emerald-500 block text-[9px] font-bold">STEP 03: IOT LINKED</span>
                          <span className="text-emerald-400 font-extrabold flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" /> COMPLETED
                          </span>
                        </div>
                        <span className="text-[9px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded font-mono font-bold">
                          ACTIVE STREAMING
                        </span>
                      </div>
                    ) : (
                      <div className="p-3 bg-[#0a1815]/40 border border-emerald-950/60 rounded-xl flex items-center justify-between transition-all duration-300">
                        <div>
                          <span className="text-slate-500 block text-[9px]">STEP 03: IOT TRANSDUCER MATCH</span>
                          <span className="text-slate-400 font-bold">HARDWARE PAIRING</span>
                        </div>
                        <Radio className="w-4 h-4 text-slate-600" />
                      </div>
                    )}
                  </div>
                </div>

                {/* Render the actual sub-tab from parent renderer */}
                <div className="border border-emerald-950/30 rounded-2xl p-0">
                  {contentRenderer("manufacturer")}
                </div>
              </motion.div>
            )}

            {activeSubTab === "manufacture_hub" && (() => {
               const selectedBatch = myBatches.find((b: any) => b.id === selectedQRBatchId);
               return (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="bg-[#091512] border border-emerald-900/60 rounded-3xl p-5 space-y-5"
                >
                  <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 border-b border-emerald-900/40 pb-3">
                    <div>
                      <h3 className="text-sm font-mono font-bold text-slate-200 uppercase">
                        Cryptographic QR & Seal Generator
                      </h3>
                      <p className="text-[10px] text-slate-400 font-mono mt-0.5">
                        Generate and print secure lot credentials signed with SHA-256 and ECDSA secp256k1 ledger hashes.
                      </p>
                    </div>
                  </div>

                  {myBatches.length === 0 ? (
                    <div className="text-center py-10 bg-slate-950/40 border border-slate-900 rounded-2xl space-y-3">
                      <QrCode className="w-12 h-12 text-slate-600 mx-auto animate-pulse" />
                      <p className="text-slate-400 text-xs font-mono">No active manufactured batch lots detected under your custody.</p>
                      <p className="text-slate-500 text-[10px] font-mono">Go to the "Plant Assembly & Lots" tab to create your first medicine batch.</p>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
                      {/* Left side selection and details */}
                      <div className="md:col-span-7 bg-slate-950/40 border border-slate-900 p-5 rounded-2xl space-y-4">
                        <div>
                          <label className="text-[10px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1.5">Select Target Batch Lot</label>
                          <select
                            value={selectedQRBatchId}
                            onChange={(e) => setSelectedQRBatchId(e.target.value)}
                            className="w-full p-3 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500 cursor-pointer"
                          >
                            <option value="">-- Select a batch lot --</option>
                            {myBatches.map((b: any) => (
                              <option key={b.id} value={b.id}>
                                {b.batch_number} - {b.medicine?.name || "ID: " + b.medicine_id}
                              </option>
                            ))}
                          </select>
                        </div>

                         {selectedBatch && (() => {
                           const data = getQRBatchData(selectedBatch);
                           return (
                            <div className="space-y-3 border-t border-slate-900/60 pt-4 text-[11px] font-mono text-slate-400">
                              <span className="text-[10px] text-emerald-400 font-bold uppercase tracking-wider block">Commitment Attributes</span>
                              <div className="grid grid-cols-2 gap-3 bg-slate-950/60 p-3 rounded-xl border border-slate-900/40">
                                <div>
                                  <span className="text-slate-600 block text-[9px] uppercase">Batch ID</span>
                                  <span className="text-slate-200 font-bold">{data.batchId}</span>
                                </div>
                                <div>
                                  <span className="text-slate-600 block text-[9px] uppercase">Medicine Name</span>
                                  <span className="text-slate-200 font-bold">{data.medName}</span>
                                </div>
                              </div>
                              <div className="grid grid-cols-2 gap-3 bg-slate-950/60 p-3 rounded-xl border border-slate-900/40">
                                <div>
                                  <span className="text-slate-600 block text-[9px] uppercase">Manufacturer</span>
                                  <span className="text-slate-200 font-bold">{data.manufacturer}</span>
                                </div>
                                <div>
                                  <span className="text-slate-600 block text-[9px] uppercase">Current Owner</span>
                                  <span className="text-slate-200 font-bold">{data.currentOwner}</span>
                                </div>
                              </div>
                              <div className="bg-slate-950/60 p-3 rounded-xl border border-slate-900/40 space-y-2">
                                <div>
                                  <span className="text-slate-600 block text-[9px] uppercase">Blockchain Transaction Hash</span>
                                  <span className="text-emerald-500 text-[10px] break-all font-semibold">{data.txHash}</span>
                                </div>
                                <div>
                                  <span className="text-slate-600 block text-[9px] uppercase">IPFS Manifest Hash (CID)</span>
                                  <span className="text-cyan-400 text-[10px] break-all font-semibold">{data.ipfsCid}</span>
                                </div>
                              </div>
                            </div>
                          );
                        })()}
                      </div>

                      {/* Right side preview & trigger */}
                      <div className="md:col-span-5 bg-slate-950/60 rounded-2xl border border-emerald-950 p-5 text-center space-y-4 shadow-inner">
                        <span className="text-[10px] font-mono font-bold text-emerald-400 block tracking-wider uppercase">
                          Cryptographic QR Preview
                        </span>
                        <div className="bg-white p-4 w-36 h-36 rounded-2xl flex items-center justify-center mx-auto shadow-2xl relative">
                          <QrCode className="w-28 h-28 text-slate-950" />
                          <div className="absolute inset-0 bg-gradient-to-tr from-emerald-500/10 to-transparent pointer-events-none rounded-2xl" />
                        </div>
                        <div className="space-y-1">
                          <p className="text-[9px] font-mono text-emerald-400 font-bold uppercase">ALGO: SHA-256 Sign-Seal</p>
                          <p className="text-[9px] font-mono text-slate-500">Commitment ID: {selectedBatch ? selectedBatch.batch_number : "BAT-XXXX-XXXX"}</p>
                        </div>

                        <button
                          type="button"
                          disabled={!selectedBatch}
                          onClick={() => setGeneratedQRBatch(selectedBatch)}
                          className="w-full py-2.5 px-4 bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-500 text-white rounded-xl text-xs font-bold font-mono transition-all duration-200 cursor-pointer flex items-center justify-center gap-1.5 shadow-lg shadow-emerald-500/10"
                        >
                          <Lock className="w-3.5 h-3.5" />
                          Generate Cryptographic QR Code
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Popup Modal for Generated QR Code */}
                  <AnimatePresence>
                    {generatedQRBatch && (() => {
                      const data = getQRBatchData(generatedQRBatch);
                      const verificationUrl =
                      `${window.location.origin}/verify/${data.batchId}`;
                       const qrPayload = verificationUrl;
                      const handleDownload = () => {
                        if (!localQrDataUrl) return;
                        const link = document.createElement('a');
                        link.href = localQrDataUrl;
                        link.download = `QR_${data.batchId}.png`;
                        document.body.appendChild(link);
                        link.click();
                        document.body.removeChild(link);
                      };

                      const handlePrint = () => {
                        window.print();
                      };

                      return (
                        <div className="fixed inset-0 bg-slate-950/85 backdrop-blur-md z-50 flex items-center justify-center p-4">
                          <style dangerouslySetInnerHTML={{ __html: `
                            @media print {
                              body * {
                                visibility: hidden !important;
                              }
                              #printable-qr-area, #printable-qr-area * {
                                visibility: visible !important;
                              }
                              #printable-qr-area {
                                position: absolute !important;
                                left: 0 !important;
                                top: 0 !important;
                                width: 100% !important;
                                height: 100% !important;
                                display: flex !important;
                                flex-direction: column !important;
                                align-items: center !important;
                                justify-content: center !important;
                                background: white !important;
                                color: black !important;
                                padding: 40px !important;
                                box-sizing: border-box !important;
                              }
                            }
                          `}} />

                          {/* Print target */}
                          <div id="printable-qr-area" className="hidden">
                            <div style={{ textAlign: 'center', fontFamily: 'monospace', padding: '20px', color: '#000', background: '#fff' }}>
                              <h2 style={{ fontSize: '20px', margin: '0 0 10px 0', textTransform: 'uppercase', letterSpacing: '1px' }}>Cryptographic Secure Lot QR Seal</h2>
                              <hr style={{ border: '1px solid #000', margin: '10px 0 20px 0' }} />
                              {localQrDataUrl ? (
                                <img src={localQrDataUrl} alt="QR Code" style={{ width: '220px', height: '220px', margin: '0 auto', border: '1px solid #ddd' }} />
                              ) : (
                                <p style={{ fontSize: '11px', color: '#666' }}>{localQrError ?? "Generating QR code..."}</p>
                              )}
                              <div style={{ marginTop: '20px', textAlign: 'left', fontSize: '11px', lineHeight: '1.6' }}>
                                <p><strong>Batch ID:</strong> {data.batchId}</p>
                                <p><strong>Medicine Name:</strong> {data.medName}</p>
                                <p><strong>Manufacturer:</strong> {data.manufacturer}</p>
                                <p><strong>Blockchain Transaction Hash:</strong> {data.txHash}</p>
                                <p><strong>IPFS CID:</strong> {data.ipfsCid}</p>
                                <p><strong>Current Owner:</strong> {data.currentOwner}</p>
                              </div>
                              <hr style={{ border: '0.5px solid #ccc', margin: '20px 0 10px 0' }} />
                              <p style={{ fontSize: '9px', color: '#666' }}>Certified Secure Supply Chain Registry • Generated: {new Date().toLocaleString()}</p>
                            </div>
                          </div>

                          {/* Screen modal popup */}
                          <motion.div 
                            initial={{ scale: 0.95, opacity: 0 }}
                            animate={{ scale: 1, opacity: 1 }}
                            exit={{ scale: 0.95, opacity: 0 }}
                            className="bg-[#0b1325] border border-slate-800 rounded-3xl w-full max-w-4xl relative shadow-2xl flex flex-col max-h-[92vh] overflow-hidden"
                          >
                            <button 
                              onClick={() => setGeneratedQRBatch(null)}
                              className="absolute top-4 right-4 p-1.5 bg-slate-900 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-white transition-colors cursor-pointer"
                            >
                              <X className="w-4 h-4" />
                            </button>

                            <div className="shrink-0 flex items-center gap-3 px-6 pt-6 pb-4 border-b border-slate-800/80">
                              <div className="shrink-0 p-2.5 bg-emerald-500/10 rounded-xl border border-emerald-500/20 text-emerald-400">
                                <Lock className="w-4 h-4" />
                              </div>
                              <div className="min-w-0">
                                <h4 className="text-xs font-bold font-mono text-emerald-400 uppercase tracking-wider">CRYPTOGRAPHIC SECURE SEAL</h4>
                                <p className="text-[10px] text-slate-400 font-mono mt-0.5">Lot credentials signed on blockchain</p>
                              </div>
                            </div>

                            <div className="flex-1 min-h-0 overflow-y-auto grid grid-cols-1 lg:grid-cols-[minmax(0,300px)_minmax(0,1fr)] gap-6 lg:gap-8 px-6 py-6 items-start">
                              <div className="flex flex-col items-center justify-center lg:justify-start lg:sticky lg:top-0">
                                <div className="shrink-0 w-[268px] max-w-full h-[268px] max-w-full bg-white p-3.5 rounded-2xl border border-emerald-500/25 shadow-xl shadow-emerald-500/5 flex items-center justify-center [&>canvas]:w-full [&>canvas]:h-full">
                                  <LocalBatchQR
                                    key={qrPayload}
                                    payload={qrPayload}
                                    onReady={(dataUrl) => { setLocalQrDataUrl(dataUrl); setLocalQrError(null); }}
                                    onError={(message) => setLocalQrError(message)}
                                  />
                                </div>
                                {localQrError ? (
                                  <p className="text-[10px] text-rose-400 font-mono mt-3 text-center max-w-[268px]">{localQrError}</p>
                                ) : (
                                  <p className="text-[10px] text-slate-400 font-mono tracking-wide mt-3 text-center max-w-[268px]">Scan to verify credentials</p>
                                )}
                              </div>

                              <div className="min-w-0 bg-slate-950/60 rounded-2xl border border-slate-800/80 divide-y divide-slate-800/60">
                                <div className="px-4 py-3">
                                  <span className="text-slate-500 block uppercase text-[9px] tracking-wider font-semibold">Batch ID</span>
                                  <span className="block text-sm text-slate-100 font-bold font-mono mt-1 break-all">{data.batchId}</span>
                                </div>
                                <div className="px-4 py-3">
                                  <span className="text-slate-500 block uppercase text-[9px] tracking-wider font-semibold">Medicine Name</span>
                                  <span className="block text-sm text-slate-100 font-semibold font-mono mt-1 break-words">{data.medName}</span>
                                </div>
                                <div className="px-4 py-3">
                                  <span className="text-slate-500 block uppercase text-[9px] tracking-wider font-semibold">Manufacturer</span>
                                  <span className="block text-sm text-slate-100 font-semibold font-mono mt-1 break-words">{data.manufacturer}</span>
                                </div>
                                <div className="px-4 py-3">
                                  <span className="text-slate-500 block uppercase text-[9px] tracking-wider font-semibold">Blockchain Transaction Hash</span>
                                  <span className="block text-xs text-emerald-400 font-mono font-semibold mt-1 break-all" title={data.txHash}>{data.txHash}</span>
                                </div>
                                <div className="px-4 py-3">
                                  <span className="text-slate-500 block uppercase text-[9px] tracking-wider font-semibold">IPFS CID</span>
                                  <span className="block text-xs text-cyan-400 font-mono font-semibold mt-1 break-all" title={data.ipfsCid}>{data.ipfsCid}</span>
                                </div>
                                <div className="px-4 py-3">
                                  <span className="text-slate-500 block uppercase text-[9px] tracking-wider font-semibold">Current Owner</span>
                                  <span className="block text-sm text-slate-100 font-semibold font-mono mt-1 break-words">{data.currentOwner}</span>
                                </div>
                              </div>
                            </div>

                            <div className="shrink-0 flex flex-col-reverse sm:flex-row gap-3 px-6 py-4 border-t border-slate-800/80 bg-slate-950/40">
                              <button
                                onClick={handleDownload}
                                disabled={!localQrDataUrl}
                                className="flex-1 py-2.5 px-4 bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-500 text-white rounded-xl text-xs font-bold font-mono transition-all duration-200 cursor-pointer disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/10"
                              >
                                <Download className="w-4 h-4" />
                                Download QR
                              </button>
                              <button
                                onClick={handlePrint}
                                disabled={!localQrDataUrl}
                                className="flex-1 py-2.5 px-4 bg-slate-900 hover:bg-slate-800 disabled:bg-slate-800 disabled:text-slate-500 border border-slate-800 text-slate-300 rounded-xl text-xs font-bold font-mono transition-all duration-200 cursor-pointer disabled:cursor-not-allowed flex items-center justify-center gap-2"
                              >
                                <Printer className="w-4 h-4" />
                                Print QR
                              </button>
                            </div>
                          </motion.div>
                        </div>
                      );
                    })()}
                  </AnimatePresence>
                </motion.div>
              );
            })()}

            {activeSubTab === "iot_reg" && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="bg-[#091512] border border-emerald-900/60 rounded-3xl p-5 space-y-5"
              >
                <div className="flex items-center justify-between border-b border-emerald-900/40 pb-2.5">
                  <h3 className="text-sm font-mono font-bold text-slate-200 uppercase">
                    Facility IoT Device Registrar
                  </h3>
                  <button
                    type="button"
                    onClick={fetchIotDevices}
                    className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer"
                    title="Refresh devices"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                  </button>
                </div>

                {/* Registered Devices List */}
                <div className="space-y-2">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-emerald-500 font-bold flex items-center gap-1.5">
                    <Activity className="w-3.5 h-3.5" /> REGISTERED DEVICES
                  </span>
                  {iotLoading && (
                    <div className="text-xs font-mono text-slate-400 py-4 text-center animate-pulse">Loading IoT devices...</div>
                  )}
                  {!iotLoading && iotError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{iotError}</span>
                    </div>
                  )}
                  {!iotLoading && !iotError && iotDevices.length === 0 && (
                    <div className="text-xs font-mono text-slate-500 py-4 text-center bg-slate-950/40 border border-slate-900 rounded-xl">
                      No IoT devices registered.
                    </div>
                  )}
                  {!iotLoading && iotDevices.map((device: any) => (
                    <div key={device.id} className="p-3.5 bg-slate-950/60 border border-emerald-950 rounded-xl flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs font-mono">
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <Cpu className="w-3.5 h-3.5 text-emerald-400" />
                          <span className="font-bold text-slate-200">{device.device_name}</span>
                          <span className="text-[9px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded font-mono">{device.device_id}</span>
                        </div>
                        <div className="text-[10px] text-slate-500 pl-5">
                          Type: <span className="text-slate-300">{device.device_type}</span>
                          {device.location && <> &nbsp;·&nbsp; Location: <span className="text-slate-300">{device.location}</span></>}
                          {device.batch_id && <> &nbsp;·&nbsp; Batch: <span className="text-cyan-400">{device.batch_id}</span></>}
                        </div>
                      </div>
                      <span className={`text-[9px] font-bold px-2 py-1 rounded border font-mono shrink-0 ${
                        device.status === "Active"
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                          : "bg-slate-800 text-slate-400 border-slate-700"
                      }`}>
                        {device.status}
                      </span>
                    </div>
                  ))}
                </div>

                {/* Bind Device to Batch */}
                <div className="border border-emerald-900/40 rounded-2xl p-4 bg-slate-950/40 space-y-3">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-emerald-500 font-bold flex items-center gap-1.5">
                    <Link2 className="w-3.5 h-3.5" /> BIND DEVICE TO BATCH
                  </span>
                  <p className="text-[10px] text-slate-500 font-mono">Associate an unbound IoT sensor with one of your authorized batch lots.</p>

                  {bindError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{bindError}</span>
                    </div>
                  )}
                  {bindSuccess && (
                    <div className="p-3 bg-emerald-950/30 border border-emerald-500/20 text-emerald-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{bindSuccess}</span>
                    </div>
                  )}

                  <form onSubmit={handleBindDevice} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1">Select Device</label>
                      <select
                        value={bindForm.device_id}
                        onChange={e => setBindForm({ ...bindForm, device_id: e.target.value })}
                        className="w-full p-2.5 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                      >
                        <option value="">-- Choose device --</option>
                        {iotDevices.map((d: any) => (
                          <option key={d.id} value={d.device_id}>{d.device_name} ({d.device_id}) {d.batch_id ? "[BOUND]" : ""}</option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1">Select Batch</label>
                      <select
                        value={bindForm.batch_id}
                        onChange={e => setBindForm({ ...bindForm, batch_id: e.target.value })}
                        className="w-full p-2.5 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                      >
                        <option value="">-- Choose batch --</option>
                        {myBatches.map((b: any) => (
                          <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name || "N/A"}</option>
                        ))}
                      </select>
                    </div>
                    <div className="sm:col-span-2">
                      <button type="submit" disabled={!bindForm.device_id || !bindForm.batch_id || bindLoading} className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-500 text-white rounded-xl text-xs font-bold font-mono transition-all cursor-pointer flex items-center gap-1.5">
                        {bindLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Link2 className="w-3.5 h-3.5" />}
                        {bindLoading ? "Binding..." : "Bind Device to Batch"}
                      </button>
                    </div>
                  </form>
                </div>

                {/* Live DHT11 Telemetry Panel */}
                <div className="border border-teal-900/40 rounded-2xl p-4 bg-slate-950/40 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-teal-400 font-bold flex items-center gap-1.5">
                      <Thermometer className="w-3.5 h-3.5" /> LIVE DHT11 READINGS
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        const bound = iotDevices.find((d: any) => d.batch_id) ?? iotDevices[0];
                        if (bound) fetchLatestTelemetry(bound.device_id, bound.batch_id);
                        else setTelemetryFetchError("No IoT device registered — register a device to view live quality data.");
                      }}
                      className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer"
                      title="Refresh telemetry"
                    >
                      <RefreshCw className="w-3 h-3" />
                    </button>
                  </div>

                  {telemetryLoading && (
                    <p className="text-xs font-mono text-slate-400 animate-pulse text-center py-2">Loading telemetry...</p>
                  )}
                  {!telemetryLoading && telemetryFetchError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{telemetryFetchError}</span>
                    </div>
                  )}
                  {!telemetryLoading && !telemetryFetchError && iotDevices.length === 0 && (
                    <div className="p-3 bg-amber-950/30 border border-amber-500/20 text-amber-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>No IoT device registered — register a device to view live quality data.</span>
                    </div>
                  )}
                  {!telemetryLoading && !telemetryFetchError && !latestTelemetry && iotDevices.length > 0 && (
                    <p className="text-xs font-mono text-slate-500 text-center py-3 bg-slate-900/40 rounded-xl border border-slate-800">
                      No telemetry received yet. Connect the DHT11 hardware bridge or start the simulator.
                    </p>
                  )}
                  {!telemetryLoading && latestTelemetry && (
                    <div className="grid grid-cols-2 gap-3">
                      <div className="bg-slate-900/60 border border-emerald-900/40 rounded-xl p-3 text-center">
                        <Thermometer className="w-5 h-5 text-amber-400 mx-auto mb-1" />
                        <span className="text-2xl font-bold font-mono text-amber-300">{latestTelemetry.temperature.toFixed(1)}</span>
                        <span className="text-xs text-slate-400 font-mono"> °C</span>
                        <p className="text-[9px] font-mono text-slate-500 mt-1 uppercase tracking-wider">Temperature</p>
                      </div>
                      <div className="bg-slate-900/60 border border-blue-900/40 rounded-xl p-3 text-center">
                        <Activity className="w-5 h-5 text-blue-400 mx-auto mb-1" />
                        <span className="text-2xl font-bold font-mono text-blue-300">{latestTelemetry.humidity.toFixed(1)}</span>
                        <span className="text-xs text-slate-400 font-mono"> %</span>
                        <p className="text-[9px] font-mono text-slate-500 mt-1 uppercase tracking-wider">Humidity</p>
                      </div>
                      <div className="col-span-2 bg-slate-900/40 border border-slate-800 rounded-xl px-3 py-2 text-[10px] font-mono space-y-2">
                        <div className="flex flex-wrap gap-x-2 justify-between"><span className="text-slate-500">Device:</span><span className="text-slate-300">{latestTelemetry.device_id}</span></div>
                        <div className="flex flex-wrap gap-x-2 justify-between"><span className="text-slate-500">Recorded:</span><span className="text-slate-300">{formatRecordedTime(latestTelemetry.timestamp)}</span></div>
                        <div className="flex flex-wrap gap-x-2 justify-between"><span className="text-slate-500">Location:</span>{telemetryLocation ? <span className="text-slate-300">{telemetryLocation} <a href={`https://www.google.com/maps?q=${encodeURIComponent(`${latestTelemetry.gps_latitude},${latestTelemetry.gps_longitude}`)}`} target="_blank" rel="noreferrer" className="text-emerald-400 hover:underline">Open location</a></span> : <span className="text-slate-400">GPS unavailable</span>}</div>
                      </div>
                      <div className="col-span-2 text-center">
                        <span className={`text-[9px] font-mono px-3 py-1 rounded-full uppercase tracking-wider ${
                          latestTelemetry.sensor_status === "ERROR"
                            ? "bg-rose-500/10 text-rose-400 border border-rose-500/20"
                            : latestTelemetry.sensor_status === "CALIBRATING"
                              ? "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                              : telemetryFreshness === "stale"
                                ? "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                                : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                        }`}>
                          {latestTelemetry.sensor_status === "ERROR"
                            ? "⚠ SENSOR ERROR — CHECK HARDWARE"
                            : latestTelemetry.sensor_status === "CALIBRATING"
                              ? "⏳ SENSOR CALIBRATING"
                              : telemetryFreshness === "stale"
                                ? "⚠ SENSOR OK — STALE DATA"
                                : "● SENSOR OK — LIVE DATA"}
                        </span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Batch Telemetry Inspector */}
                <div className="border-t border-emerald-900/40 pt-4 space-y-3">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-teal-400 font-bold flex items-center gap-1.5">
                    <Thermometer className="w-3.5 h-3.5" /> BATCH TELEMETRY INSPECTOR
                  </span>
                  <p className="text-[10px] text-slate-500 font-mono">Select a batch to inspect cold-chain telemetry, violations, and sensor status.</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1">Select Batch</label>
                      <select
                        value={selectedMfrBatchId}
                        onChange={e => setSelectedMfrBatchId(e.target.value)}
                        className="w-full p-2.5 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                      >
                        <option value="">-- Choose batch --</option>
                        {myBatches.map((b: any) => (
                          <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name || "N/A"}</option>
                        ))}
                      </select>
                    </div>
                    <div className="flex items-end">
                      <button
                        onClick={() => selectedMfrBatchId && fetchMfrTrackingDetail(selectedMfrBatchId)}
                        disabled={!selectedMfrBatchId || mfrTrackingLoading}
                        className="px-4 py-2.5 bg-teal-500/15 hover:bg-teal-500/25 border border-teal-500/30 text-teal-300 font-bold text-[10px] rounded-xl uppercase tracking-wider flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                      >
                        {mfrTrackingLoading ? <RefreshCw className="w-3 h-3 animate-spin" /> : <Activity className="w-3 h-3" />}
                        {mfrTrackingLoading ? "Loading..." : "Inspect Telemetry"}
                      </button>
                    </div>
                  </div>

                  {mfrTrackingError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{mfrTrackingError}</span>
                    </div>
                  )}

                  {mfrTrackingDetail && (() => {
                    const detail = mfrTrackingDetail;
                    const latest = detail.latest_telemetry;
                    const statusColor = detail.cold_chain_status === "SAFE"
                      ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/20"
                      : detail.cold_chain_status === "UNSAFE"
                        ? "text-rose-400 bg-rose-500/10 border-rose-500/20"
                        : "text-amber-400 bg-amber-500/10 border-amber-500/20";
                    const batchStatusColor = (() => {
                      const s = detail.status?.toLowerCase();
                      if (s === "delivered" || s === "completed" || s === "active") return "text-emerald-400 bg-emerald-500/10 border-emerald-500/20";
                      if (s === "in transit" || s === "in_transit" || s === "shipped" || s === "dispatched") return "text-blue-400 bg-blue-500/10 border-blue-500/20";
                      if (s === "recalled" || s === "rejected" || s === "failed") return "text-rose-400 bg-rose-500/10 border-rose-500/20";
                      return "text-amber-400 bg-amber-500/10 border-amber-500/20";
                    })();
                    return (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div className="bg-slate-900/60 border border-emerald-900/40 rounded-xl p-3 space-y-2">
                          <span className="text-[10px] font-mono font-bold text-teal-400 uppercase tracking-wider block">Batch Info</span>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Batch:</span>
                            <span className="text-slate-300">{detail.batch_number}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Medicine:</span>
                            <span className="text-slate-300">{detail.medicine_name}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Status:</span>
                            <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${batchStatusColor}`}>{detail.status}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Allowed Temp:</span>
                            <span className="text-slate-300">{detail.allowed_temperature}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Allowed Hum:</span>
                            <span className="text-slate-300">{detail.allowed_humidity}</span>
                          </div>
                        </div>

                         {latest && (
                           <div className="bg-slate-900/60 border border-emerald-900/40 rounded-xl p-3 space-y-2">
                             <span className="text-[10px] font-mono font-bold text-teal-400 uppercase tracking-wider block">Latest Telemetry</span>
                             <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                               <span className="text-slate-500">Temperature:</span>
                               <span className="text-slate-300">{latest.temperature != null ? `${latest.temperature.toFixed(1)} °C` : "N/A"}</span>
                             </div>
                             <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                               <span className="text-slate-500">Humidity:</span>
                               <span className="text-slate-300">{latest.humidity != null ? `${latest.humidity.toFixed(1)} %` : "N/A"}</span>
                             </div>
                             <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                               <span className="text-slate-500">Status:</span>
                               <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${statusColor}`}>{detail.cold_chain_status || "N/A"}</span>
                             </div>
                             <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                               <span className="text-slate-500">Device:</span>
                               <span className="text-slate-300">{latest.device_id || "N/A"}</span>
                             </div>
                             <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                               <span className="text-slate-500">Recorded:</span>
                               <span className="text-slate-300">{latest.timestamp ? new Date(latest.timestamp).toLocaleString() : "N/A"}</span>
                             </div>
                             <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                               <span className="text-slate-500">GPS:</span>
                               <span className="text-slate-300">
                                 {latest.gps && latest.gps.latitude != null && latest.gps.longitude != null
                                   ? <a href={`https://www.google.com/maps?q=${latest.gps.latitude},${latest.gps.longitude}`} target="_blank" rel="noreferrer" className="text-emerald-400 hover:underline">Open location</a>
                                   : "GPS unavailable"}
                               </span>
                             </div>
                           </div>
                         )}

                        <div className="bg-slate-900/60 border border-emerald-900/40 rounded-xl p-3 space-y-2">
                          <span className="text-[10px] font-mono font-bold text-teal-400 uppercase tracking-wider block">Violations</span>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Total Readings:</span>
                            <span className="text-slate-300">{detail.total_telemetry_readings}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Violation Count:</span>
                            <span className={detail.violation_count > 0 ? "text-rose-400 font-bold" : "text-emerald-400 font-bold"}>{detail.violation_count}</span>
                          </div>
                          {detail.latest_violation && (
                            <div className="text-[10px] font-mono text-slate-400">
                              <span className="text-slate-500">Latest Violation:</span> {new Date(detail.latest_violation.timestamp).toLocaleString()}
                            </div>
                          )}
                        </div>

                        <div className="bg-slate-900/60 border border-emerald-900/40 rounded-xl p-3 space-y-2">
                          <span className="text-[10px] font-mono font-bold text-teal-400 uppercase tracking-wider block">Current Owner</span>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Owner:</span>
                            <span className="text-slate-300">{detail.current_owner || "N/A"}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Stage:</span>
                            <span className="text-slate-300">{detail.current_stage || "N/A"}</span>
                          </div>
                          <div className="flex flex-wrap gap-x-2 justify-between text-[10px] font-mono">
                            <span className="text-slate-500">Manufacturer:</span>
                            <span className="text-slate-300">{detail.manufacturer || "N/A"}</span>
                          </div>
                        </div>
                      </div>
                    );
                  })()}
                </div>

                {/* Register New Device Form */}
                <div className="border-t border-emerald-900/40 pt-4 space-y-3">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-emerald-500 font-bold flex items-center gap-1.5">
                    <Radio className="w-3.5 h-3.5" /> REGISTER NEW DEVICE
                  </span>
                  <p className="text-xs text-slate-400 font-mono">
                    Binds an active cold-chain IoT environmental sensor to this facility.
                  </p>

                  {iotRegError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{iotRegError}</span>
                    </div>
                  )}
                  {iotRegSuccess && (
                    <div className="p-3 bg-emerald-950/30 border border-emerald-500/20 text-emerald-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{iotRegSuccess}</span>
                    </div>
                  )}

                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      setIotRegError(null);
                      setIotRegSuccess(null);
                      if (!iotDeviceForm.device_id.trim() || !iotDeviceForm.device_name.trim()) {
                        setIotRegError("Device ID and Device Name are required.");
                        return;
                      }
                      try {
                        const res = await fetch("/api/iot-devices", {
                          method: "POST",
                          headers: {
                            "Authorization": `Bearer ${p.token}`,
                            "Content-Type": "application/json"
                          },
                          body: JSON.stringify({
                            device_id: iotDeviceForm.device_id.trim(),
                            device_name: iotDeviceForm.device_name.trim(),
                            device_type: iotDeviceForm.device_type,
                            location: iotDeviceForm.location.trim() || undefined,
                            batch_id: iotDeviceForm.batch_id.trim() || undefined,
                            manufacturer_id: p.user?.id,
                            status: "Active"
                          })
                        });
                        if (res.ok) {
                          setIotRegSuccess(`Device '${iotDeviceForm.device_id.trim()}' registered successfully.`);
                          setIotDeviceForm({ device_id: "", device_name: "", device_type: "DHT11", location: "", batch_id: "" });
                          fetchIotDevices();
                        } else {
                          const err = await res.json().catch(() => ({}));
                          setIotRegError(err.detail || "Failed to register device.");
                        }
                      } catch {
                        setIotRegError("Network error: could not reach IoT device API.");
                      }
                    }}
                    className="space-y-3"
                  >
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="flex flex-col gap-1.5">
                        <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold pl-1">Device ID *</label>
                        <input
                          type="text"
                          placeholder="e.g. DHT11-002"
                          value={iotDeviceForm.device_id}
                          onChange={(e) => setIotDeviceForm({ ...iotDeviceForm, device_id: e.target.value })}
                          className="p-2.5 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                          required
                        />
                      </div>
                      <div className="flex flex-col gap-1.5">
                        <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold pl-1">Device Name *</label>
                        <input
                          type="text"
                          placeholder="e.g. Cold Chain DHT11 Sensor 02"
                          value={iotDeviceForm.device_name}
                          onChange={(e) => setIotDeviceForm({ ...iotDeviceForm, device_name: e.target.value })}
                          className="p-2.5 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                          required
                        />
                      </div>
                      <div className="flex flex-col gap-1.5">
                        <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold pl-1">Sensor Type</label>
                        <select
                          value={iotDeviceForm.device_type}
                          onChange={(e) => setIotDeviceForm({ ...iotDeviceForm, device_type: e.target.value })}
                          className="p-2.5 bg-slate-950 border border-emerald-900/50 text-emerald-400 rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                        >
                          <option value="DHT11">DHT11</option>
                          <option value="DHT22">DHT22</option>
                          <option value="ESP32">ESP32</option>
                          <option value="MULTISENSOR">Multi-Sensor</option>
                        </select>
                      </div>
                      <div className="flex flex-col gap-1.5">
                        <label className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold pl-1">Location</label>
                        <input
                          type="text"
                          placeholder="e.g. Manufacturing Plant - Cold Storage"
                          value={iotDeviceForm.location}
                          onChange={(e) => setIotDeviceForm({ ...iotDeviceForm, location: e.target.value })}
                          className="p-2.5 bg-slate-950 border border-emerald-900/50 text-white rounded-xl text-xs font-mono focus:outline-none focus:border-emerald-500"
                        />
                      </div>
                    </div>
                    <button type="submit" className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-bold font-mono transition-colors cursor-pointer flex items-center gap-1.5">
                      <Radio className="w-4 h-4 text-white animate-pulse" /> Register IoT Device
                    </button>
                  </form>
                </div>
              </motion.div>
            )}

            {activeSubTab === "iot_reg" && (() => {
              const criticalAlerts = ccAlerts.filter((a: any) => a.severity === "Critical" || a.severity === "Emergency");
              const warningAlerts = ccAlerts.filter((a: any) => a.severity === "High" || a.severity === "Warning");
              const otherAlerts = ccAlerts.filter((a: any) => !["Critical", "Emergency", "High", "Warning"].includes(a.severity));

              return (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="bg-[#091512] border border-emerald-900/60 rounded-3xl p-5 space-y-5"
                >
                  <div className="flex items-center justify-between border-b border-emerald-900/40 pb-2.5">
                    <h3 className="text-sm font-mono font-bold text-slate-200 uppercase">
                      Cold Chain Alerts
                    </h3>
                    <button
                      type="button"
                      onClick={fetchCcAlerts}
                      className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer"
                      title="Refresh alerts"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 rounded-xl text-center">
                      <span className="text-[10px] font-mono text-rose-400 font-bold uppercase">Critical</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{criticalAlerts.length}</p>
                    </div>
                    <div className="p-3 bg-amber-950/30 border border-amber-500/20 rounded-xl text-center">
                      <span className="text-[10px] font-mono text-amber-400 font-bold uppercase">Warning</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{warningAlerts.length}</p>
                    </div>
                    <div className="p-3 bg-slate-950/30 border border-slate-700 rounded-xl text-center">
                      <span className="text-[10px] font-mono text-slate-400 font-bold uppercase">Other</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{otherAlerts.length}</p>
                    </div>
                  </div>

                  {ccAlertsLoading && (
                    <p className="text-xs font-mono text-slate-400 animate-pulse text-center py-4">Loading alerts...</p>
                  )}
                  {!ccAlertsLoading && ccAlertsError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{ccAlertsError}</span>
                    </div>
                  )}
                  {!ccAlertsLoading && !ccAlertsError && ccAlerts.length === 0 && (
                    <div className="text-xs font-mono text-slate-500 py-4 text-center bg-slate-950/40 border border-slate-900 rounded-xl">
                      No active cold chain alerts. All monitored batches are within permitted limits.
                    </div>
                  )}
                  {!ccAlertsLoading && !ccAlertsError && ccAlerts.length > 0 && (
                    <div className="space-y-2 max-h-[500px] overflow-y-auto pr-1">
                      {ccAlerts.map((alert: any) => (
                        <div key={alert.id} className={`p-3.5 border rounded-xl flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs font-mono ${
                          alert.severity === "Critical" || alert.severity === "Emergency"
                            ? "bg-rose-950/20 border-rose-500/20"
                            : alert.severity === "High" || alert.severity === "Warning"
                              ? "bg-amber-950/20 border-amber-500/20"
                              : "bg-slate-950/40 border-slate-800"
                        }`}>
                          <div className="space-y-0.5 flex-1">
                            <div className="flex items-center gap-2">
                              <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${
                                alert.severity === "Critical" || alert.severity === "Emergency"
                                  ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                  : alert.severity === "High" || alert.severity === "Warning"
                                    ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                                    : "bg-slate-500/10 text-slate-400 border-slate-500/20"
                              }`}>{alert.severity}</span>
                              <span className="font-bold text-slate-200">{alert.type}</span>
                            </div>
                            <p className="text-[10px] text-slate-400 leading-relaxed">{alert.message}</p>
                            <div className="text-[10px] text-slate-500 flex flex-wrap gap-x-3 gap-y-1">
                              {alert.medicine_name && <span>Medicine: {alert.medicine_name}</span>}
                              {alert.device_id && <span>Device: {alert.device_id}</span>}
                              {alert.temperature != null && <span>Temp: {alert.temperature}°C</span>}
                              {alert.humidity != null && <span>Hum: {alert.humidity}%</span>}
                              {alert.allowed_temperature_min != null && <span>Allowed: {alert.allowed_temperature_min}–{alert.allowed_temperature_max}°C</span>}
                              {alert.allowed_humidity_min != null && <span>Humidity: {alert.allowed_humidity_min}–{alert.allowed_humidity_max}%</span>}
                            </div>
                            <span className="text-[9px] text-slate-600">{new Date(alert.timestamp).toLocaleString()}</span>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            {alert.status === "Active" && (
                              <>
                                <button onClick={() => handleCcAcknowledge(alert.id)} className="px-2 py-1 bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Acknowledge</button>
                                <button onClick={() => handleCcResolve(alert.id)} className="px-2 py-1 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Resolve</button>
                              </>
                            )}
                            <span className={`text-[9px] font-bold px-2 py-1 rounded border ${
                              alert.status === "Active"
                                ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                : alert.status === "Acknowledged"
                                  ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                                  : "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                            }`}>{alert.status}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </motion.div>
              );
            })()}

            {activeSubTab === "iot_reg" && (() => {
              // Resolve batch and medicine from latestTelemetry.batch_id
              const batch = latestTelemetry?.batch_id
                ? p.batches?.find((b: any) => b.id === latestTelemetry.batch_id) ?? null
                : null;
              const medicine = batch?.medicine ?? null;

              // Filter alerts for this batch, active only
              const batchAlerts: any[] = latestTelemetry?.batch_id
                ? qiAlerts.filter((a: any) => a.batch_id === latestTelemetry.batch_id)
                : [];
              const activeAlerts = batchAlerts.filter((a: any) => a.status === "Active");
              const hasCriticalActive = activeAlerts.some((a: any) => a.severity === "Critical");
              const hasHighActive = activeAlerts.some((a: any) => a.severity === "High");

              // Threshold analysis
              const temp = latestTelemetry?.temperature ?? null;
              const hum = latestTelemetry?.humidity ?? null;
              const tempOk = medicine && temp !== null
                ? temp >= medicine.min_temp && temp <= medicine.max_temp
                : null;
              const humOk = medicine && hum !== null
                ? hum >= medicine.min_humidity && hum <= medicine.max_humidity
                : null;

              // Overall status
              type QiStatus = "NO DATA" | "SAFE" | "WARNING" | "CRITICAL";
              let overallStatus: QiStatus = "NO DATA";
              if (!latestTelemetry) {
                overallStatus = "NO DATA";
              } else if (tempOk === false || humOk === false || hasCriticalActive) {
                overallStatus = "CRITICAL";
              } else if (hasHighActive) {
                overallStatus = "WARNING";
              } else if (tempOk === true && humOk === true && activeAlerts.length === 0) {
                overallStatus = "SAFE";
              } else if (latestTelemetry && !medicine) {
                overallStatus = "WARNING";
              }

              const statusColors: Record<QiStatus, string> = {
                "SAFE":    "text-emerald-400 border-emerald-500/40 bg-emerald-950/30",
                "WARNING": "text-amber-400 border-amber-500/40 bg-amber-950/20",
                "CRITICAL":"text-rose-400 border-rose-500/40 bg-rose-950/20",
                "NO DATA": "text-slate-400 border-slate-600/40 bg-slate-900/30",
              };
              const statusDot: Record<QiStatus, string> = {
                "SAFE":    "bg-emerald-400",
                "WARNING": "bg-amber-400 animate-pulse",
                "CRITICAL":"bg-rose-400 animate-ping",
                "NO DATA": "bg-slate-500",
              };

              const isLoading = qiAlertsLoading || telemetryLoading || qiRefreshing;

              return (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="bg-[#091512] border border-emerald-900/60 rounded-3xl p-5 space-y-5"
                >
                  {/* Header */}
                  <div className="flex items-center justify-between border-b border-emerald-900/40 pb-3">
                    <h3 className="text-sm font-mono font-bold text-slate-200 uppercase flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4 text-lime-400" /> Cold-Chain Quality Inspector
                    </h3>
                    <div className="flex items-center gap-2">
                      <span className="text-[9px] font-mono bg-amber-500/10 text-amber-400 border border-amber-500/20 px-2 py-0.5 rounded-full uppercase tracking-wider">
                        ⚠ SIMULATED SENSOR DATA — DEVELOPMENT MODE
                      </span>
                      <button
                        type="button"
                        onClick={handleQiRefresh}
                        disabled={isLoading}
                        className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer disabled:opacity-50"
                        title="Refresh quality data"
                      >
                        <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
                      </button>
                    </div>
                  </div>

                  {/* Error banners */}
                  {(qiAlertsError || telemetryFetchError) && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{qiAlertsError || telemetryFetchError}</span>
                    </div>
                  )}

                  {/* Overall Status Banner */}
                  <div className={`p-4 rounded-2xl border flex items-center gap-4 ${statusColors[overallStatus]}`}>
                    <div className="shrink-0">
                      <div className={`w-3 h-3 rounded-full ${statusDot[overallStatus]}`} />
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-base font-extrabold font-mono tracking-widest uppercase">
                          {overallStatus}
                        </span>
                        {overallStatus === "SAFE" && (
                          <span className="text-[10px] font-mono text-emerald-500">All parameters within medicine storage limits. No active violations.</span>
                        )}
                        {overallStatus === "CRITICAL" && (
                          <span className="text-[10px] font-mono text-rose-400">Storage parameter violation detected. Immediate review required.</span>
                        )}
                        {overallStatus === "WARNING" && (
                          <span className="text-[10px] font-mono text-amber-400">Non-critical active condition. Monitor closely.</span>
                        )}
                        {overallStatus === "NO DATA" && (
                          <span className="text-[10px] font-mono text-slate-500">No telemetry received. Start the DHT11 simulator.</span>
                        )}
                      </div>
                      <p className="text-[9px] font-mono mt-1 opacity-70 uppercase tracking-wider">
                        Rule/ML-assisted risk assessment · Sensor and alert analysis
                      </p>
                    </div>
                    <FileCheck className="w-6 h-6 shrink-0 opacity-60" />
                  </div>

                  {/* Device / Batch / Medicine info row */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-mono">
                    <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-3 space-y-0.5">
                      <span className="text-[9px] text-slate-500 uppercase tracking-wider block">Device</span>
                      <span className="text-slate-200 font-bold">{latestTelemetry?.device_id ?? "—"}</span>
                    </div>
                    <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-3 space-y-0.5">
                      <span className="text-[9px] text-slate-500 uppercase tracking-wider block">Batch</span>
                      <span className="text-slate-200 font-bold">{batch?.batch_number ?? (latestTelemetry ? "Batch not found" : "—")}</span>
                    </div>
                    <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-3 space-y-0.5">
                      <span className="text-[9px] text-slate-500 uppercase tracking-wider block">Medicine</span>
                      <span className="text-slate-200 font-bold">{medicine?.name ?? (batch ? "Medicine not linked" : "—")}</span>
                    </div>
                  </div>

                  {latestTelemetry && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {/* Latest Sensor Reading */}
                      <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-4 space-y-3">
                        <span className="text-[10px] font-mono font-bold text-teal-400 uppercase tracking-wider block">
                          Latest Sensor Reading
                        </span>
                        <div className="grid grid-cols-2 gap-3">
                          <div className="bg-slate-900/60 border border-emerald-900/30 rounded-xl p-3 text-center">
                            <Thermometer className="w-4 h-4 text-amber-400 mx-auto mb-1" />
                            <span className="text-xl font-bold font-mono text-amber-300">{temp?.toFixed(1) ?? "—"}</span>
                            <span className="text-xs text-slate-400 font-mono"> °C</span>
                            <p className="text-[9px] font-mono text-slate-500 mt-0.5 uppercase">Temperature</p>
                          </div>
                          <div className="bg-slate-900/60 border border-blue-900/30 rounded-xl p-3 text-center">
                            <Activity className="w-4 h-4 text-blue-400 mx-auto mb-1" />
                            <span className="text-xl font-bold font-mono text-blue-300">{hum?.toFixed(1) ?? "—"}</span>
                            <span className="text-xs text-slate-400 font-mono"> %</span>
                            <p className="text-[9px] font-mono text-slate-500 mt-0.5 uppercase">Humidity</p>
                          </div>
                        </div>
                        <div className="text-[10px] font-mono text-slate-500 flex justify-between">
                          <span>Last updated:</span>
                          <span className="text-slate-300">
                            {latestTelemetry.timestamp
                              ? new Date(latestTelemetry.timestamp + "Z").toLocaleString()
                              : "—"}
                          </span>
                        </div>
                      </div>

                      {/* Medicine Storage Requirements */}
                      <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-4 space-y-3">
                        <span className="text-[10px] font-mono font-bold text-lime-400 uppercase tracking-wider block">
                          Medicine Storage Requirements
                        </span>
                        {medicine ? (
                          <div className="space-y-2 text-xs font-mono">
                            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
                              <span className="text-slate-500">Temperature:</span>
                              <span className="text-emerald-400 font-bold">{medicine.min_temp}°C – {medicine.max_temp}°C</span>
                            </div>
                            <div className="flex justify-between items-center py-1.5">
                              <span className="text-slate-500">Humidity:</span>
                              <span className="text-blue-400 font-bold">{medicine.min_humidity}% – {medicine.max_humidity}%</span>
                            </div>
                          </div>
                        ) : (
                          <p className="text-xs font-mono text-slate-500 py-2">
                            {batch ? "Medicine record not linked to this batch." : "Batch not found in loaded data."}
                          </p>
                        )}

                        {/* Temperature Analysis */}
                        {medicine && temp !== null && (
                          <div className={`rounded-xl p-3 border text-xs font-mono ${
                            tempOk
                              ? "bg-emerald-950/20 border-emerald-500/20 text-emerald-400"
                              : "bg-rose-950/20 border-rose-500/30 text-rose-400"
                          }`}>
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-sm">{temp.toFixed(1)}°C</span>
                              <span className={`text-[9px] font-bold uppercase px-2 py-0.5 rounded border ${
                                tempOk
                                  ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400"
                                  : "bg-rose-500/10 border-rose-500/30 text-rose-400"
                              }`}>
                                {tempOk ? "WITHIN RANGE" : "HIGH TEMPERATURE VIOLATION"}
                              </span>
                            </div>
                            <p className="text-[10px] mt-1 opacity-80">Required: {medicine.min_temp}°C – {medicine.max_temp}°C</p>
                          </div>
                        )}

                        {/* Humidity Analysis */}
                        {medicine && hum !== null && (
                          <div className={`rounded-xl p-3 border text-xs font-mono ${
                            humOk
                              ? "bg-emerald-950/20 border-emerald-500/20 text-emerald-400"
                              : "bg-rose-950/20 border-rose-500/30 text-rose-400"
                          }`}>
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-sm">{hum.toFixed(1)}%</span>
                              <span className={`text-[9px] font-bold uppercase px-2 py-0.5 rounded border ${
                                humOk
                                  ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400"
                                  : "bg-rose-500/10 border-rose-500/30 text-rose-400"
                              }`}>
                                {humOk ? "WITHIN RANGE" : "HUMIDITY VIOLATION"}
                              </span>
                            </div>
                            <p className="text-[10px] mt-1 opacity-80">Required: {medicine.min_humidity}% – {medicine.max_humidity}%</p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Active Alerts */}
                  <div className="space-y-2">
                    <span className="text-[10px] font-mono font-bold text-rose-400 uppercase tracking-wider flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5" />
                      Active Alerts
                      {activeAlerts.length > 0 && (
                        <span className="ml-1 px-1.5 py-0.5 bg-rose-500/20 text-rose-400 border border-rose-500/30 rounded text-[9px] font-bold">
                          {activeAlerts.length}
                        </span>
                      )}
                    </span>

                    {qiAlertsLoading && (
                      <p className="text-xs font-mono text-slate-400 animate-pulse py-2">Loading alerts...</p>
                    )}

                    {!qiAlertsLoading && latestTelemetry && activeAlerts.length === 0 && (
                      <div className="p-3 bg-emerald-950/20 border border-emerald-500/20 text-emerald-400 text-xs font-mono rounded-xl">
                        No active cold-chain alerts for this batch.
                      </div>
                    )}

                    {!qiAlertsLoading && !latestTelemetry && (
                      <div className="p-3 bg-slate-900/40 border border-slate-800 text-slate-500 text-xs font-mono rounded-xl">
                        No telemetry data. Start the DHT11 simulator to begin monitoring.
                      </div>
                    )}

                    {activeAlerts.map((alert: any) => (
                      <div
                        key={alert.id}
                        className={`p-3.5 rounded-xl border text-xs font-mono space-y-1.5 ${
                          alert.severity === "Critical"
                            ? "bg-rose-950/20 border-rose-500/30"
                            : alert.severity === "High"
                            ? "bg-amber-950/20 border-amber-500/30"
                            : "bg-slate-900/40 border-slate-700"
                        }`}
                      >
                        <div className="flex items-center justify-between flex-wrap gap-2">
                          <span className={`font-bold uppercase tracking-wider ${
                            alert.severity === "Critical" ? "text-rose-400" :
                            alert.severity === "High" ? "text-amber-400" : "text-slate-300"
                          }`}>
                            {alert.type}
                          </span>
                          <div className="flex items-center gap-2">
                            <span className={`text-[9px] font-bold px-2 py-0.5 rounded border uppercase ${
                              alert.severity === "Critical"
                                ? "bg-rose-500/10 border-rose-500/30 text-rose-400"
                                : alert.severity === "High"
                                ? "bg-amber-500/10 border-amber-500/30 text-amber-400"
                                : "bg-slate-800 border-slate-700 text-slate-400"
                            }`}>
                              {alert.severity}
                            </span>
                            <span className="text-[9px] bg-rose-500/10 border border-rose-500/20 text-rose-400 px-2 py-0.5 rounded uppercase">
                              {alert.status}
                            </span>
                          </div>
                        </div>
                        <p className={`leading-relaxed ${
                          alert.severity === "Critical" ? "text-rose-300" :
                          alert.severity === "High" ? "text-amber-300" : "text-slate-400"
                        }`}>
                          {alert.message}
                        </p>
                        <p className="text-[9px] text-slate-500">Batch: {alert.batch_id} · Medicine: {alert.medicine_name || "—"} · Device: {alert.device_id || "—"}</p>
                        <p className="text-[9px] text-slate-500">Temperature: {alert.temperature ?? "—"} °C · Humidity: {alert.humidity ?? "—"} % · {alert.gps_latitude != null && alert.gps_longitude != null ? <a href={`https://www.google.com/maps?q=${alert.gps_latitude},${alert.gps_longitude}`} target="_blank" rel="noreferrer" className="text-emerald-400 hover:underline">Open location</a> : "GPS unavailable"}</p>
                        <p className="text-[9px] text-slate-500">
                          {alert.timestamp ? new Date(alert.timestamp + "Z").toLocaleString() : "—"}
                        </p>
                      </div>
                    ))}

                    {/* Show resolved/ignored alerts count if any */}
                    {batchAlerts.length > activeAlerts.length && (
                      <p className="text-[10px] font-mono text-slate-500 pt-1">
                        + {batchAlerts.length - activeAlerts.length} resolved/ignored alert(s) not shown.
                      </p>
                    )}
                  </div>
                </motion.div>
              );
            })()}

            {activeSubTab === "manufacture_hub" && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="bg-[#091512] border border-emerald-900/60 rounded-3xl p-5 space-y-4"
              >
                <h3 className="text-sm font-mono font-bold text-slate-200 uppercase border-b border-emerald-900/40 pb-2.5">
                  Finished Stock Batch Lots
                </h3>
                <div className="space-y-2.5 max-h-[320px] overflow-y-auto pr-1">
                  {p.batches && p.batches.length > 0 ? (
                    p.batches.slice(0, 5).map((b: any) => (
                      <div key={b.id} className="p-3.5 bg-slate-950/60 border border-emerald-950 rounded-xl flex justify-between items-center text-xs font-mono hover:bg-slate-900/20 transition-colors">
                        <div>
                          <span className="font-bold text-slate-200 block">Lot Number: {b.batch_number}</span>
                          <span className="text-[10px] text-slate-500 mt-0.5 block">Quantity: {b.quantity} | Current Status: <span className="text-emerald-400 font-bold">{b.status}</span></span>
                        </div>
                        <div className="text-right">
                          <span className="text-cyan-400 text-[10px] font-bold block">{b.manufacture_date}</span>
                          {b.blockchain_registration_status === "FAILED" ? (
                            <span className="text-[8px] bg-rose-500/10 text-rose-400 border border-rose-500/20 rounded px-1.5 py-0.5 mt-1 inline-block">CHAIN_OFFLINE</span>
                          ) : (
                            <span className="text-[8px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded px-1.5 py-0.5 mt-1 inline-block">SIGNED_ON_CHAIN</span>
                          )}
                        </div>
                      </div>
                    ))
                  ) : (
                    <p className="text-center text-slate-600 py-6 text-xs font-mono">No manufactured lots registered in local Sqlite system.</p>
                  )}
                </div>
              </motion.div>
            )}

{activeSubTab === "redistribution" && (() => {
              // Only show Accepted suggestions where this manufacturer is the source owner
              const queue = (p.aiSuggestions || []).filter((s: any) =>
                s.status === "Accepted" && s.source_owner_id === p.user?.id
              );

              return (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="bg-[#091512] border border-emerald-900/60 rounded-3xl p-5 space-y-5"
                >
                  <div className="flex items-center justify-between border-b border-emerald-900/40 pb-3">
                    <h3 className="text-sm font-mono font-bold text-slate-200 uppercase flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4 text-purple-400" /> Redistribution Queue
                    </h3>
                    <button
                      type="button"
                      onClick={() => p.fetchAiSuggestions?.()}
                      className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer"
                      title="Refresh queue"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="p-3 bg-slate-950/40 border border-emerald-900/40 rounded-xl text-[11px] font-mono text-slate-400 leading-relaxed">
                    Accepted AI redistribution suggestions awaiting execution by this source owner. Confirm to move the accepted quantity to the target recipient.
                  </div>

                  {queue.length === 0 ? (
                    <div className="p-10 text-center bg-slate-950/40 border border-slate-900 rounded-2xl space-y-2">
                      <Sparkles className="w-10 h-10 text-slate-600 mx-auto animate-pulse" />
                      <p className="text-slate-400 text-xs font-mono">No accepted redistribution suggestions assigned to you.</p>
                      <p className="text-slate-600 text-[10px] font-mono">Accepted suggestions will appear here once an admin approves an AI redistribution where your node is the source owner.</p>
                    </div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left border-collapse text-xs">
                        <thead>
                          <tr className="border-b border-slate-900 text-slate-500 font-mono">
                            <th className="p-4">BATCH</th>
                            <th className="p-4 text-center">QUANTITY</th>
                            <th className="p-4">TARGET</th>
                            <th className="p-4 text-center">AI CONFIDENCE</th>
                            <th className="p-4">REASON</th>
                            <th className="p-4 text-center">ACTION</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-900/50">
                          {queue.map((s: any) => {
                            const batch = p.batches?.find((b: any) => b.id === s.batch_id);
                            const target = p.usersList?.find((u: any) => u.id === s.target_owner_id);
                            const isExecuting = p.executingSuggestionId === s.id;
                            return (
                              <tr key={s.id} className="hover:bg-slate-900/30">
                                <td className="p-4">
                                  <div className="flex flex-col">
                                    <span className="font-bold text-slate-200">{batch?.batch_number || "Unknown Batch"}</span>
                                    <span className="text-[10px] font-mono text-slate-500 mt-0.5">{batch?.medicine?.name || "ID: " + s.batch_id}</span>
                                  </div>
                                </td>
                                <td className="p-4 text-center font-bold font-mono text-emerald-400">{s.suggested_quantity} Units</td>
                                <td className="p-4">
                                  <span className="font-mono text-slate-300">{target?.username || s.target_owner_id.slice(0, 10) + "..."}</span>
                                </td>
                                <td className="p-4 text-center">
                                  <span className="px-2 py-0.5 bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded font-mono text-[10px] font-bold">
                                    {(s.ai_confidence_score * 100).toFixed(0)}%
                                  </span>
                                </td>
                                <td className="p-4 text-slate-300 leading-relaxed max-w-xs">{s.reason || "—"}</td>
                                <td className="p-4 text-center">
                                  <button
                                    onClick={() => p.handleExecuteRedistribution?.(s.id)}
                                    disabled={isExecuting}
                                    className="px-3 py-1.5 bg-emerald-500/10 hover:bg-emerald-500/20 disabled:opacity-50 disabled:cursor-not-allowed text-emerald-400 border border-emerald-500/20 rounded-lg text-[10px] font-bold font-mono uppercase transition-all cursor-pointer flex items-center gap-1.5 mx-auto"
                                  >
                                    <RefreshCw className={`w-3.5 h-3.5 ${isExecuting ? "animate-spin" : ""}`} />
                                    {isExecuting ? "Executing..." : "Execute Redistribution"}
                                  </button>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </motion.div>
              );
            })()}

            {activeSubTab === "history" && (
              <motion.div key="history" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                {contentRenderer("history")}
              </motion.div>
            )}

            {/* INTEGRATE BACKEND SERVICES FOR HISTORY & SUMMARY OUTSIDE SPECIFIC BULKS */}
            {activeSubTab === "spoilage_prediction" && (
              <>
              <ManufacturerSpoilageSection p={p} />
              <motion.div
                key={activeSubTab}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                {contentRenderer(activeSubTab)}
              </motion.div>
              </>
            )}

            {activeSubTab === "analytics" && (
              <motion.div
                key="analytics"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="bg-slate-950/40 border border-emerald-900/60 rounded-2xl p-4"
              >
                <MedicineAnalytics token={p.token} role={p.user?.role} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Technical Footer Area */}
        <div className="mt-8 pt-4 border-t border-emerald-900/40 flex flex-col sm:flex-row justify-between items-center gap-3 text-[10px] font-mono text-slate-500">
          <span className="flex items-center gap-1">Validated Manufacturer ID: <span className="text-slate-300">{p.user?.id}</span></span>
          <span className="text-right">Current Protocol: FDA CFR 21 Part 11</span>
        </div>

      </div>
    </div>
  );
}




