import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Activity,
  Thermometer,
  Droplets,
  MapPin,
  Share2,
  Package,
  Clock,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Truck,
  Boxes,
  ArrowDown,
} from "lucide-react";

type BatchSummary = {
  id: string;
  batch_number: string;
  medicine_name: string;
  status: string;
  current_owner: string | null;
  latest_transfer: {
    from_role: string | null;
    to_role: string | null;
    status: string | null;
    dispatched_at: string | null;
    received_at: string | null;
    current_temperature: number | null;
    current_humidity: number | null;
    cold_chain_status: string | null;
  } | null;
  latest_telemetry: {
    temperature: number | null;
    humidity: number | null;
    timestamp: string | null;
    gps: { latitude: number; longitude: number } | null;
  } | null;
  cold_chain_status: string;
  allowed_temperature: string;
  allowed_humidity: string;
};

type TelemetryReading = {
  id: string;
  temperature: number | null;
  humidity: number | null;
  timestamp: string | null;
  status: string;
  device_id: string | null;
  gps_latitude: number | null;
  gps_longitude: number | null;
};

type TransferRecord = {
  id: string;
  from_role: string | null;
  to_role: string | null;
  from_location: string | null;
  to_location: string | null;
  status: string;
  dispatched_at: string | null;
  received_at: string | null;
  sender: string | null;
  receiver: string | null;
  current_temperature: number | null;
  current_humidity: number | null;
  cold_chain_status: string | null;
  blockchain_tx_hash: string | null;
};

type TrackingDetail = {
  batch_id: string;
  batch_number: string;
  medicine_name: string;
  quantity: number | null;
  status: string;
  current_owner: string | null;
  manufacturer: string | null;
  cold_chain_status: string;
  latest_telemetry: {
    temperature: number | null;
    humidity: number | null;
    timestamp: string | null;
    device_id: string | null;
    sensor_status: string | null;
    gps: { latitude: number; longitude: number } | null;
  } | null;
  allowed_temperature: string;
  allowed_humidity: string;
  telemetry_history: TelemetryReading[];
  transfer_history: TransferRecord[];
  total_telemetry_readings: number;
  violation_count: number;
  latest_violation: TelemetryReading | null;
  current_stage: string | null;
  current_status: string | null;
};

export default function TrackingPage({ p }: { p: any }) {
  const [batches, setBatches] = useState<BatchSummary[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<TrackingDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [batchAlerts, setBatchAlerts] = useState<any[]>([]);
  const [alertsLoading, setAlertsLoading] = useState(false);

  const fetchBatches = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/tracking", {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to load tracking data");
      }
      const data = await res.json();
      setBatches(data);
    } catch (e: any) {
      setError(e.message || "Network error");
    } finally {
      setLoading(false);
    }
  };

  const fetchDetail = async (batchId: string) => {
    setDetailLoading(true);
    setBatchAlerts([]);
    try {
      const res = await fetch(`/api/tracking/${encodeURIComponent(batchId)}`, {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to load batch detail");
      }
      const data = await res.json();
      setSelectedBatch(data);
    } catch (e: any) {
      setError(e.message || "Network error");
    } finally {
      setDetailLoading(false);
    }
  };

  const fetchBatchAlerts = async (batchId: string) => {
    setAlertsLoading(true);
    setBatchAlerts([]);
    try {
      const res = await fetch("/api/alerts/active", {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        const all = await res.json();
        setBatchAlerts(all.filter((a: any) => a.batch_id === batchId));
      }
    } catch {
      // ignore
    } finally {
      setAlertsLoading(false);
    }
  };

  useEffect(() => {
    if (selectedBatch?.batch_id) {
      fetchBatchAlerts(selectedBatch.batch_id);
    }
  }, [selectedBatch?.batch_id]);

  useEffect(() => {
    fetchBatches();
  }, []);

  const getStatusColor = (status: string | null) => {
    if (!status) return "text-slate-400 bg-slate-500/10 border-slate-500/20";
    const s = status.toLowerCase();
    if (s.includes("in_transit") || s.includes("in transit")) return "text-amber-300 bg-amber-500/10 border-amber-500/20";
    if (s.includes("received") || s.includes("delivered")) return "text-emerald-300 bg-emerald-500/10 border-emerald-500/20";
    if (s.includes("dispatched")) return "text-blue-300 bg-blue-500/10 border-blue-500/20";
    if (s.includes("unsafe")) return "text-rose-300 bg-rose-500/10 border-rose-500/20";
    if (s.includes("safe")) return "text-emerald-300 bg-emerald-500/10 border-emerald-500/20";
    return "text-slate-300 bg-slate-500/10 border-slate-500/20";
  };

  const getStatusLabel = (status: string | null) => {
    if (!status) return "UNKNOWN";
    return status.toUpperCase();
  };

  const formatDate = (iso: string | null) => {
    if (!iso) return "N/A";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "N/A";
    return d.toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  };

  const getRoleIcon = (role: string | null) => {
    if (!role) return <Boxes className="w-3.5 h-3.5" />;
    const r = role.toLowerCase();
    if (r.includes("manufacturer")) return <Package className="w-3.5 h-3.5" />;
    if (r.includes("distributor")) return <Truck className="w-3.5 h-3.5" />;
    if (r.includes("pharmacy")) return <Activity className="w-3.5 h-3.5" />;
    if (r.includes("hospital")) return <CheckCircle2 className="w-3.5 h-3.5" />;
    return <Boxes className="w-3.5 h-3.5" />;
  };

  // Builds a continuous custody chain purely from the real transfer records:
  // origin node = first transfer's source, then one destination node per transfer.
  // No stages are hardcoded or invented — only what the API returns is rendered.
  const renderCustodyTimeline = () => {
    if (!selectedBatch) return null;
    const trs = selectedBatch.transfer_history;
    if (trs.length === 0) return null;
    const nodes = [
      { role: trs[0].from_role, owner: trs[0].sender, location: trs[0].from_location, key: `origin-${trs[0].id}` },
      ...trs.map((t) => ({ role: t.to_role, owner: t.receiver, location: t.to_location, key: t.id })),
    ];
    return (
      <div className="relative pl-5 space-y-1.5">
        <div className="absolute left-[7px] top-3 bottom-3 w-px bg-gradient-to-b from-emerald-500/50 via-slate-700 to-slate-800" />
        {nodes.map((node, i) => {
          const transfer = i === 0 ? null : trs[i - 1];
          const isCurrentOwner = !!node.owner && node.owner === selectedBatch.current_owner;
          return (
            <motion.div
              key={node.key}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: i * 0.12, ease: "easeOut" }}
              className="relative"
            >
              <span
                className={`absolute -left-[19px] top-4 w-3.5 h-3.5 rounded-full border-2 ${
                  isCurrentOwner
                    ? "bg-emerald-400 border-emerald-200 shadow-[0_0_12px_rgba(52,211,153,0.7)]"
                    : "bg-slate-800 border-slate-600"
                }`}
              />
              {/* Edge: the real transfer that reached this node */}
              {transfer && (
                <div className="ml-2 mb-1.5 p-2.5 bg-slate-950/60 border border-slate-900 rounded-xl space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 min-w-0">
                      {getRoleIcon(transfer.from_role)}
                      <span className="text-[10px] font-mono text-slate-300 font-bold truncate">{transfer.from_role || "Unknown"}</span>
                      <ArrowDown className="w-3 h-3 text-emerald-400 shrink-0" />
                      {getRoleIcon(transfer.to_role)}
                      <span className="text-[10px] font-mono text-slate-300 font-bold truncate">{transfer.to_role || "Unknown"}</span>
                    </div>
                    <span className={`shrink-0 text-[9px] font-mono font-bold px-2 py-0.5 rounded border ${getStatusColor(transfer.status)}`}>
                      {transfer.status.toUpperCase()}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-[10px] font-mono text-slate-500">
                    <div className="flex items-center gap-1 min-w-0">
                      <MapPin className="w-3 h-3 shrink-0 text-slate-600" />
                      <span className="truncate">From: {transfer.from_location || "N/A"}</span>
                    </div>
                    <div className="flex items-center gap-1 min-w-0">
                      <MapPin className="w-3 h-3 shrink-0 text-slate-600" />
                      <span className="truncate">To: {transfer.to_location || "N/A"}</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Clock className="w-3 h-3 shrink-0 text-slate-600" />
                      Dispatched: {formatDate(transfer.dispatched_at)}
                    </div>
                    <div className="flex items-center gap-1">
                      <Clock className="w-3 h-3 shrink-0 text-slate-600" />
                      Received: {formatDate(transfer.received_at)}
                    </div>
                    <div>Sender: {transfer.sender || "N/A"}</div>
                    <div>Receiver: {transfer.receiver || "N/A"}</div>
                    <div>Temp: {transfer.current_temperature != null ? `${transfer.current_temperature}°C` : "N/A"}</div>
                    <div>Humidity: {transfer.current_humidity != null ? `${transfer.current_humidity}%` : "N/A"}</div>
                  </div>
                  {transfer.cold_chain_status && (
                    <div className={`text-[10px] font-mono font-bold ${transfer.cold_chain_status === "UNSAFE" ? "text-rose-400" : "text-emerald-400"}`}>
                      Cold-chain: {transfer.cold_chain_status.toUpperCase()}
                    </div>
                  )}
                  {transfer.blockchain_tx_hash && (
                    <div className="text-[9px] font-mono text-slate-500 truncate" title={transfer.blockchain_tx_hash}>
                      Tx: {transfer.blockchain_tx_hash}
                    </div>
                  )}
                </div>
              )}
              {/* Node: custody point reached */}
              <div className={`ml-2 p-2.5 rounded-xl border space-y-1 ${isCurrentOwner ? "bg-emerald-500/10 border-emerald-500/40" : "bg-[#0b1325] border-slate-900"}`}>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    {getRoleIcon(node.role)}
                    <span className={`text-[11px] font-mono font-bold truncate ${isCurrentOwner ? "text-emerald-300" : "text-slate-200"}`}>
                      {node.role || "Unknown"}
                    </span>
                  </div>
                  {isCurrentOwner && (
                    <span className="shrink-0 text-[8px] font-mono font-bold px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 uppercase tracking-wider">
                      Current Owner
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1 min-w-0 text-[10px] font-mono text-slate-500">
                  <MapPin className="w-3 h-3 shrink-0 text-slate-600" />
                  <span className="truncate">{node.owner || "N/A"}{node.location ? ` — ${node.location}` : ""}</span>
                </div>
              </div>
            </motion.div>
          );
        })}
      </div>
    );
  };

  const renderInTransitHighlight = (item: BatchSummary) => {
    const transfer = item.latest_transfer;
    if (!transfer || transfer.status !== "IN_TRANSIT") return null;
    return (
      <div className="mt-3 p-3 bg-amber-500/5 border border-amber-500/20 rounded-xl space-y-2">
        <div className="flex items-center gap-2">
          <Truck className="w-4 h-4 text-amber-400" />
          <span className="text-[10px] font-mono font-bold text-amber-300 uppercase tracking-wider">In Transit</span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-[10px] font-mono">
          <div>
            <span className="text-slate-500">Temperature:</span>
            <span className="text-slate-200 ml-1">{transfer.current_temperature != null ? `${transfer.current_temperature}°C` : "N/A"}</span>
          </div>
          <div>
            <span className="text-slate-500">Humidity:</span>
            <span className="text-slate-200 ml-1">{transfer.current_humidity != null ? `${transfer.current_humidity}%` : "N/A"}</span>
          </div>
          <div>
            <span className="text-slate-500">Allowed Temp:</span>
            <span className="text-slate-200 ml-1">{item.allowed_temperature}</span>
          </div>
          <div>
            <span className="text-slate-500">Allowed Hum:</span>
            <span className="text-slate-200 ml-1">{item.allowed_humidity}</span>
          </div>
        </div>
        {item.latest_telemetry && (
          <div className="text-[10px] font-mono text-slate-400">
            Latest telemetry: {formatDate(item.latest_telemetry.timestamp)}
          </div>
        )}
        {transfer.cold_chain_status && (
          <div className={`text-[10px] font-mono font-bold ${transfer.cold_chain_status === "UNSAFE" ? "text-rose-400" : "text-emerald-400"}`}>
            Cold-chain: {transfer.cold_chain_status.toUpperCase()}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
        <div>
          <h3 className="text-lg font-bold text-white tracking-tight">Supply Chain Tracking</h3>
          <p className="text-slate-400 text-xs mt-0.5">Real-time tracking of batches in transit, including temperature, humidity, and cold-chain status.</p>
        </div>
        <button
          onClick={fetchBatches}
          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all cursor-pointer"
        >
          <Activity className="w-4 h-4" />
        </button>
      </div>

      {error && (
        <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs rounded-xl">{error}</div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Batch List */}
        <div className="xl:col-span-4 space-y-4">
          <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider mb-3">Trackable Batches</h4>
            {loading && <p className="text-slate-500 text-[10px] font-mono">Loading...</p>}
            {!loading && batches.length === 0 && (
              <p className="text-slate-500 text-[10px] font-mono">No batches available for tracking.</p>
            )}
            <div className="space-y-2 max-h-[600px] overflow-y-auto">
              {batches.map((b) => (
                <button
                  key={b.id}
                  onClick={() => fetchDetail(b.id)}
                  className={`w-full text-left p-3 rounded-xl border transition-all cursor-pointer ${
                    selectedBatch?.batch_id === b.id
                      ? "bg-emerald-500/10 border-emerald-500/30"
                      : "bg-slate-950/40 border-slate-900 hover:border-slate-800"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-200 font-mono">{b.batch_number}</span>
                    <span className={`text-[9px] font-mono font-bold px-2 py-0.5 rounded border ${getStatusColor(b.status)}`}>
                      {getStatusLabel(b.status)}
                    </span>
                  </div>
                  <p className="text-[10px] text-slate-400 mt-1">{b.medicine_name}</p>
                  {b.latest_transfer && (
                    <div className="mt-2 text-[10px] font-mono text-slate-500">
                      {b.latest_transfer.from_role} → {b.latest_transfer.to_role}
                    </div>
                  )}
                  {renderInTransitHighlight(b)}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Detail Panel */}
        <div className="xl:col-span-8">
          {detailLoading && (
            <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl">
              <p className="text-slate-500 text-[10px] font-mono">Loading batch details...</p>
            </div>
          )}

          {!detailLoading && !selectedBatch && (
            <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl text-center py-10">
              <Activity className="w-8 h-8 text-slate-600 mx-auto mb-3" />
              <p className="text-slate-500 text-xs font-mono">Select a batch from the list to view tracking details.</p>
            </div>
          )}

          {!detailLoading && selectedBatch && (
            <div className="space-y-6">
              {/* Batch Header */}
              <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl">
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider">Batch Overview</h4>
                    <p className="text-lg font-bold text-white font-mono mt-1">{selectedBatch.batch_number}</p>
                    <p className="text-xs text-slate-400">{selectedBatch.medicine_name} · Qty: {selectedBatch.quantity ?? "N/A"}</p>
                  </div>
                  <span className={`text-[10px] font-mono font-bold px-3 py-1 rounded border ${getStatusColor(selectedBatch.current_status)}`}>
                    {getStatusLabel(selectedBatch.current_status)}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-4 mt-4">
                  <div>
                    <span className="text-[10px] font-mono text-slate-500 uppercase">Current Owner</span>
                    <p className="text-xs text-slate-200 font-bold">{selectedBatch.current_owner || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-[10px] font-mono text-slate-500 uppercase">Manufacturer</span>
                    <p className="text-xs text-slate-200 font-bold">{selectedBatch.manufacturer || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-[10px] font-mono text-slate-500 uppercase">Current Stage</span>
                    <p className="text-xs text-slate-200 font-bold">{selectedBatch.current_stage || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-[10px] font-mono text-slate-500 uppercase">Cold-chain</span>
                    <p className={`text-xs font-bold ${selectedBatch.cold_chain_status === "UNSAFE" ? "text-rose-400" : "text-emerald-400"}`}>
                      {selectedBatch.cold_chain_status.toUpperCase()}
                    </p>
                  </div>
                </div>
              </div>

              {/* In-Transit Live Panel */}
              {selectedBatch.latest_telemetry && selectedBatch.current_status === "IN_TRANSIT" && (
                <div className="bg-amber-500/5 border border-amber-500/20 p-5 rounded-2xl space-y-3">
                  <div className="flex items-center gap-2">
                    <Truck className="w-5 h-5 text-amber-400" />
                    <h4 className="text-xs font-mono text-amber-300 font-bold uppercase tracking-wider">Live In-Transit Monitoring</h4>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase">Temperature</span>
                      <p className="text-sm text-white font-bold font-mono">
                        {selectedBatch.latest_telemetry.temperature != null ? `${selectedBatch.latest_telemetry.temperature}°C` : "N/A"}
                      </p>
                      <p className="text-[10px] text-slate-400">Allowed: {selectedBatch.allowed_temperature}</p>
                    </div>
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase">Humidity</span>
                      <p className="text-sm text-white font-bold font-mono">
                        {selectedBatch.latest_telemetry.humidity != null ? `${selectedBatch.latest_telemetry.humidity}%` : "N/A"}
                      </p>
                      <p className="text-[10px] text-slate-400">Allowed: {selectedBatch.allowed_humidity}</p>
                    </div>
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase">Latest Telemetry</span>
                      <p className="text-xs text-slate-200 font-mono">{formatDate(selectedBatch.latest_telemetry.timestamp)}</p>
                    </div>
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase">GPS Location</span>
                      <p className="text-xs text-slate-200 font-mono">
                        {selectedBatch.latest_telemetry.gps ? `${selectedBatch.latest_telemetry.gps.latitude.toFixed(4)}, ${selectedBatch.latest_telemetry.gps.longitude.toFixed(4)}` : "GPS unavailable"}
                      </p>
                    </div>
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase">Device ID</span>
                      <p className="text-xs text-slate-200 font-mono">{selectedBatch.latest_telemetry.device_id || "N/A"}</p>
                    </div>
                  </div>
                </div>
              )}

              {/* Cold-chain Summary */}
              <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-3">
                <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider">Cold-chain Summary</h4>
                <div className="grid grid-cols-2 gap-4 text-[10px] font-mono">
                  <div>
                    <span className="text-slate-500">Temperature Range:</span>
                    <p className="text-slate-200">
                      {selectedBatch.telemetry_history.length > 0
                        ? `${Math.min(...selectedBatch.telemetry_history.filter(t => t.temperature != null).map(t => t.temperature!))}°C – ${Math.max(...selectedBatch.telemetry_history.filter(t => t.temperature != null).map(t => t.temperature!))}°C`
                        : "N/A"}
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Humidity Range:</span>
                    <p className="text-slate-200">
                      {selectedBatch.telemetry_history.length > 0
                        ? `${Math.min(...selectedBatch.telemetry_history.filter(t => t.humidity != null).map(t => t.humidity!))}% – ${Math.max(...selectedBatch.telemetry_history.filter(t => t.humidity != null).map(t => t.humidity!))}%`
                        : "N/A"}
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Total Readings:</span>
                    <p className="text-slate-200">{selectedBatch.total_telemetry_readings}</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Violations:</span>
                    <p className={selectedBatch.violation_count > 0 ? "text-rose-400" : "text-emerald-400"}>{selectedBatch.violation_count}</p>
                  </div>
                </div>
                {selectedBatch.latest_violation && (
                  <div className="p-3 bg-rose-500/5 border border-rose-500/20 rounded-xl">
                    <span className="text-[10px] font-mono text-rose-400 font-bold uppercase">Latest Violation</span>
                    <p className="text-xs text-slate-200 font-mono mt-1">{formatDate(selectedBatch.latest_violation.timestamp)}</p>
                    <p className="text-xs text-slate-300 font-mono">
                      {selectedBatch.latest_violation.temperature != null ? `${selectedBatch.latest_violation.temperature}°C` : ""}
                      {selectedBatch.latest_violation.temperature != null && selectedBatch.latest_violation.humidity != null ? " / " : ""}
                      {selectedBatch.latest_violation.humidity != null ? `${selectedBatch.latest_violation.humidity}%` : ""}
                      {" "}
                      <span className="text-rose-400 font-bold">{selectedBatch.latest_violation.status.toUpperCase()}</span>
                    </p>
                  </div>
                )}
              </div>

              {/* Active Alerts */}
              <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-3">
                <h4 className="text-xs font-mono text-rose-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5" /> Active Alerts ({batchAlerts.length})
                </h4>
                {alertsLoading && (
                  <p className="text-slate-500 text-[10px] font-mono animate-pulse">Loading alerts...</p>
                )}
                {!alertsLoading && batchAlerts.length === 0 && (
                  <p className="text-slate-500 text-[10px] font-mono">No active alerts for this batch.</p>
                )}
                {!alertsLoading && batchAlerts.length > 0 && (
                  <div className="space-y-2 max-h-[300px] overflow-y-auto">
                    {batchAlerts.map((alert: any) => (
                      <div key={alert.id} className={`p-3 rounded-xl border text-xs font-mono ${
                        alert.severity === "Critical" || alert.severity === "Emergency"
                          ? "bg-rose-500/5 border-rose-500/20"
                          : alert.severity === "High" || alert.severity === "Warning"
                            ? "bg-amber-500/5 border-amber-500/20"
                            : "bg-slate-900/40 border-slate-700"
                      }`}>
                        <div className="flex items-center justify-between flex-wrap gap-2">
                          <span className={`font-bold uppercase tracking-wider ${
                            alert.severity === "Critical" ? "text-rose-400" :
                            alert.severity === "High" ? "text-amber-400" : "text-slate-300"
                          }`}>
                            {alert.type}
                          </span>
                          <span className={`text-[9px] font-bold px-2 py-0.5 rounded border ${
                            alert.severity === "Critical"
                              ? "bg-rose-500/10 border-rose-500/30 text-rose-400"
                              : alert.severity === "High"
                              ? "bg-amber-500/10 border-amber-500/30 text-amber-400"
                              : "bg-slate-800 border-slate-700 text-slate-400"
                          }`}>
                            {alert.severity}
                          </span>
                        </div>
                        <p className={`text-[10px] mt-1 ${
                          alert.severity === "Critical" ? "text-rose-300" :
                          alert.severity === "High" ? "text-amber-300" : "text-slate-400"
                        }`}>
                          {alert.message}
                        </p>
                        <p className="text-[9px] text-slate-500 mt-1">
                          Temperature: {alert.temperature ?? "—"} °C · Humidity: {alert.humidity ?? "—"} %
                          {alert.gps_latitude != null && alert.gps_longitude != null && (
                            <span> · <a href={`https://www.google.com/maps?q=${alert.gps_latitude},${alert.gps_longitude}`} target="_blank" rel="noreferrer" className="text-emerald-400 hover:underline">Open location</a></span>
                          )}
                        </p>
                        <p className="text-[9px] text-slate-600">{formatDate(alert.timestamp)}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Transfer History — custody timeline */}
              <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-3">
                <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                  <Share2 className="w-3.5 h-3.5" /> Transfer History
                </h4>
                {selectedBatch.transfer_history.length === 0 && (
                  <p className="text-slate-500 text-[10px] font-mono">No transfer records yet.</p>
                )}
                {selectedBatch.transfer_history.length > 0 && (
                  <div className="max-h-[460px] overflow-y-auto pr-1">
                    {renderCustodyTimeline()}
                  </div>
                )}
              </div>

              {/* Telemetry History */}
              <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-3">
                <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                  <Activity className="w-3.5 h-3.5" /> Telemetry History
                </h4>
                {selectedBatch.telemetry_history.length === 0 && (
                  <p className="text-slate-500 text-[10px] font-mono">No telemetry records yet.</p>
                )}
                <div className="space-y-2 max-h-[400px] overflow-y-auto">
                  {selectedBatch.telemetry_history.map((t) => (
                    <div key={t.id} className="flex items-center justify-between p-2 bg-slate-950/60 border border-slate-900 rounded-xl">
                      <div className="flex items-center gap-3">
                        <div className="flex items-center gap-1">
                          <Thermometer className="w-3 h-3 text-slate-400" />
                          <span className="text-[10px] font-mono text-slate-200">{t.temperature != null ? `${t.temperature}°C` : "N/A"}</span>
                        </div>
                        <div className="flex items-center gap-1">
                          <Droplets className="w-3 h-3 text-slate-400" />
                          <span className="text-[10px] font-mono text-slate-200">{t.humidity != null ? `${t.humidity}%` : "N/A"}</span>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className={`text-[9px] font-mono font-bold px-2 py-0.5 rounded border ${getStatusColor(t.status)}`}>
                          {t.status.toUpperCase()}
                        </span>
                        <span className="text-[10px] font-mono text-slate-500">{formatDate(t.timestamp)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
