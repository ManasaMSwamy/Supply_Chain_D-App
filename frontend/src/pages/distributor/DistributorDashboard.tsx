import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import MedicineAnalytics from "../../components/MedicineAnalytics";
import {
  Workflow,
  MapPin,
  TrendingUp,
  Globe,
  Database,
  FileText,
  AlertTriangle,
  RefreshCw,
  Truck,
  Compass,
  List,
  Navigation,
  Clock,
  Map,
  Shield,
  Activity,
  Zap,
  Calendar,
  Filter,
  AlertOctagon,
  BarChart3
} from "lucide-react";

export default function DistributorDashboard({ p, sidebarHeader, contentRenderer }: { p: any; sidebarHeader: React.ReactNode; contentRenderer: (tab: string) => React.ReactNode }) {
  const [activeSubTab, setActiveSubTab] = useState<string>("shipments");
  const [shipmentsSub, setShipmentsSub] = useState<string>("handover");
  const [trackingSub, setTrackingSub] = useState<string>("telemetry");
  const [selectedVehicle, setSelectedVehicle] = useState<string>("");
  const [isRefreshingGPS, setIsRefreshingGPS] = useState(false);
  const [vehicles, setVehicles] = useState<any[]>([]);
  const [vehiclesLoading, setVehiclesLoading] = useState(false);
  const [vehiclesError, setVehiclesError] = useState<string | null>(null);
  const [selectedBatchDetail, setSelectedBatchDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [trackingAlerts, setTrackingAlerts] = useState<any[]>([]);
  const [trackingAlertsLoading, setTrackingAlertsLoading] = useState(false);
  const [trackingSpoilageData, setTrackingSpoilageData] = useState<any>(null);
  const [trackingSpoilageLoading, setTrackingSpoilageLoading] = useState(false);
  const [expiryData, setExpiryData] = useState<any[]>([]);
  const [expiryLoading, setExpiryLoading] = useState(false);
  const [expiryError, setExpiryError] = useState<string | null>(null);
  const [expiryFilter, setExpiryFilter] = useState<string>("All");
  const [spoilageData, setSpoilageData] = useState<any>(null);
  const [spoilageLoading, setSpoilageLoading] = useState(false);
  const [spoilageError, setSpoilageError] = useState<string | null>(null);
  const [selectedSpoilageBatch, setSelectedSpoilageBatch] = useState<string>("");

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
    if (p.token && p.user?.role === "Distributor" && activeSubTab === "tracking") {
      fetchCcAlerts();
    }
  }, [p.token, activeSubTab]);

  // Protected route check for Distributor role
  if (!p.user || p.user.role !== "Distributor") {
    return (
      <div className="p-8 text-center bg-rose-950/20 border border-rose-500/20 rounded-2xl max-w-lg mx-auto my-12 shadow-2xl">
        <AlertTriangle className="w-16 h-16 text-rose-500 mx-auto mb-4 animate-bounce" />
        <h3 className="text-xl font-bold text-white uppercase tracking-wider font-mono">CRITICAL ERROR: Authorization Denied</h3>
        <p className="text-slate-400 text-xs mt-3 leading-relaxed">
          Your current security token is not configured with Distributor credentials. Access to active delivery fleets, thermal logs, and GPS tracking nodes has been blocked.
        </p>
      </div>
    );
  }

  const menuItems = [
    { id: "shipments", name: "Shipments & Expiry", icon: Truck, color: "text-orange-400", desc: "Consignments, expiry and redistribution" },
    { id: "tracking", name: "Batch Telemetry Tracker", icon: MapPin, color: "text-yellow-400", desc: "Telemetry, spoilage and cold-chain alerts" },
    { id: "analytics", name: "Medicine Analytics", icon: BarChart3, color: "text-lime-400", desc: "Batch-wise stock, telemetry, expiry & spoilage trends" },
    { id: "reports", name: "Logistics Analytics", icon: TrendingUp, color: "text-amber-300", desc: "Delivery performance analytics" }
  ];

  const fetchVehicles = async () => {
    setVehiclesLoading(true);
    setVehiclesError(null);
    try {
      const res = await fetch("/api/tracking", {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setVehicles(data);
        if (data.length > 0 && !selectedVehicle) {
          setSelectedVehicle(data[0].batch_number);
        }
      } else {
        setVehicles([]);
      }
    } catch (e) {
      setVehiclesError("Failed to load fleet telemetry.");
      setVehicles([]);
    } finally {
      setVehiclesLoading(false);
    }
  };

  const fetchBatchDetail = async (batchId: string) => {
    setDetailLoading(true);
    setDetailError(null);
    setSelectedBatchDetail(null);
    setTrackingSpoilageData(null);
    setTrackingAlerts([]);
    try {
      const res = await fetch(`/api/tracking/${encodeURIComponent(batchId)}`, {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        setSelectedBatchDetail(await res.json());
      } else {
        const err = await res.json().catch(() => ({}));
        setDetailError(err.detail || "Failed to load batch detail.");
      }
    } catch {
      setDetailError("Network error: could not reach tracking API.");
    } finally {
      setDetailLoading(false);
    }
  };

  const fetchTrackingSpoilage = async (batchId: string) => {
    setTrackingSpoilageLoading(true);
    setTrackingSpoilageData(null);
    try {
      const res = await fetch(`/api/batches/${encodeURIComponent(batchId)}/spoilage-prediction`, {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        setTrackingSpoilageData(await res.json());
      }
    } catch {
      // ignore
    } finally {
      setTrackingSpoilageLoading(false);
    }
  };

  const fetchTrackingAlerts = async () => {
    setTrackingAlertsLoading(true);
    setTrackingAlerts([]);
    try {
      const res = await fetch("/api/alerts/active", {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        const all = await res.json();
        setTrackingAlerts(all);
      }
    } catch {
      // ignore
    } finally {
      setTrackingAlertsLoading(false);
    }
  };

  const fetchExpiryData = async () => {
    setExpiryLoading(true);
    setExpiryError(null);
    try {
      const res = await fetch("/api/batches/expiry", {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setExpiryData(data);
      } else {
        setExpiryData([]);
      }
    } catch (e) {
      setExpiryError("Failed to load expiry data.");
      setExpiryData([]);
    } finally {
      setExpiryLoading(false);
    }
  };

  useEffect(() => {
    fetchVehicles();
  }, []);

  useEffect(() => {
    if (activeSubTab === "shipments") {
      fetchExpiryData();
    }
  }, [activeSubTab]);

  const fetchSpoilagePrediction = async (batchId: string) => {
    setSpoilageLoading(true);
    setSpoilageError(null);
    try {
      const res = await fetch(`/api/batches/${encodeURIComponent(batchId)}/spoilage-prediction`, {
        headers: { Authorization: `Bearer ${p.token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setSpoilageData(data);
      } else {
        const err = await res.json().catch(() => ({}));
        setSpoilageError(err.detail || "Failed to load spoilage prediction.");
        setSpoilageData(null);
      }
    } catch (e) {
      setSpoilageError("Failed to load spoilage prediction.");
      setSpoilageData(null);
    } finally {
      setSpoilageLoading(false);
    }
  };

  useEffect(() => {
    if (activeSubTab === "tracking") {
      if (!selectedSpoilageBatch && vehicles.length > 0) {
        setSelectedSpoilageBatch(vehicles[0].batch_id);
      }
      if (selectedSpoilageBatch) {
        fetchSpoilagePrediction(selectedSpoilageBatch);
      }
    }
  }, [activeSubTab, selectedSpoilageBatch]);

  const selectedVehicleData = vehicles.find(v => v.batch_number === selectedVehicle) || vehicles[0];

  useEffect(() => {
    if (activeSubTab === "tracking" && selectedVehicle) {
      fetchBatchDetail(selectedVehicle);
      fetchTrackingSpoilage(selectedVehicle);
      fetchTrackingAlerts();
    }
  }, [activeSubTab, selectedVehicle]);

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start w-full bg-[#05090e] p-2 md:p-6 rounded-3xl border border-orange-950/80 shadow-3xl">
      {/* ==================== 1. TACTICAL RADAR NAVIGATOR (SIDEBAR) ==================== */}
      <div className="xl:col-span-3 flex flex-col gap-4 bg-[#09101a] border-2 border-orange-950/60 p-5 rounded-3xl w-full shadow-2xl relative overflow-hidden">
        {/* Glow decoration */}
        <div className="absolute -bottom-10 -left-10 w-24 h-24 bg-orange-500/10 rounded-full blur-2xl" />
        
        {sidebarHeader}

        <div className="py-2 border-b border-orange-950/40 flex items-center gap-3">
          <div className="p-2 bg-orange-500/10 rounded-xl border border-orange-500/20">
            <Compass className="w-5 h-5 text-orange-400 animate-spin" style={{ animationDuration: "12s" }} />
          </div>
          <div>
            <span className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block">Logistics Gateway</span>
            <span className="text-white font-extrabold text-xs block tracking-widest font-mono text-orange-400">FLEET_TACTICAL</span>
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
                  if (item.id === "reports") p.setActiveTab("reports");
                  else if (item.id === "tracking") p.setActiveTab("tracking");
                  else p.setActiveTab("distributor");
                }}
                className={`w-full text-left p-3.5 rounded-2xl text-xs font-bold font-mono uppercase flex flex-col gap-1 transition-all duration-300 border cursor-pointer relative group overflow-hidden ${
                  isTabActive
                    ? "bg-orange-950/40 text-orange-300 border-orange-500/40 shadow-inner"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/40 border-transparent"
                }`}
              >
                {isTabActive && (
                  <motion.div 
                    layoutId="activeDistributorIndicator" 
                    className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-orange-400 to-yellow-600" 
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

      {/* ==================== 2. LOGISTICS CENTRAL BOARD (CONTENT) ==================== */}
      <div className="xl:col-span-9 bg-[#06111f] border-2 border-orange-950 rounded-3xl relative overflow-hidden shadow-2xl p-4 md:p-6 min-h-[640px] w-full flex flex-col justify-between">
        
        {/* Glow Line Indicator */}
        <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-orange-500 via-amber-500 to-yellow-400" />
        
        <div className="flex-grow space-y-6">
          {/* Main Top Header Bar */}
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center border-b border-orange-950/40 pb-5 gap-3">
            <div>
              <h2 className="text-xl font-mono font-bold text-white tracking-widest uppercase flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-orange-500 animate-ping" />
                {menuItems.find(m => m.id === activeSubTab)?.name}
              </h2>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Active Transit Command Terminal: <span className="text-orange-400">GDP-DISTRIBUTION-NODE</span>
              </p>
            </div>
            <div className="flex items-center gap-3">
              <span className="px-3 py-1.5 text-[9px] bg-orange-500/10 text-orange-400 border border-orange-500/30 rounded-lg font-mono font-bold uppercase tracking-wider flex items-center gap-1">
                <Shield className="w-3.5 h-3.5 text-orange-400" /> SECURED COLD CHAIN TRANSIT
              </span>
            </div>
          </div>

          <AnimatePresence mode="wait">
            {activeSubTab === "shipments" && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} className="space-y-4">
                <div className="flex gap-2 border-b border-orange-950/40 pb-2">
                  <button onClick={() => setShipmentsSub("handover")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${shipmentsSub==="handover"?"bg-orange-500/10 text-orange-400 border-orange-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Consignment Handover</button>
                  <button onClick={() => setShipmentsSub("expiry")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${shipmentsSub==="expiry"?"bg-rose-500/10 text-rose-400 border-rose-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Expiry & Redistribution</button>
                </div>
                {shipmentsSub === "handover" ? (
                  <div className="space-y-6">
                    <div className="bg-[#040e1a] p-4 rounded-2xl border border-orange-950/60 text-xs font-mono">
                      <span className="text-slate-400 font-bold block mb-2 uppercase tracking-wider flex items-center gap-1.5"><Activity className="w-4 h-4 text-orange-400" /> Secure Transit Consignment Handovers</span>
                      <p className="text-slate-300 leading-relaxed">Acknowledge receipts from verified plant laboratories or initiate multi-signature transfers to hospitals or pharmacies. Enter the batch identifiers inside the logistics transfer wizard below to execute transactions.</p>
                    </div>
                    <div className="border border-orange-950/30 rounded-2xl p-0">{contentRenderer("distributor")}</div>
                  </div>
                ) : (
                  <div className="bg-[#061224] border border-orange-950 rounded-2xl p-5 space-y-4 font-mono">
                    <h3 className="text-xs font-bold text-slate-300 uppercase border-b border-orange-950 pb-2 flex items-center gap-1.5"><Calendar className="w-4 h-4 text-rose-400" /> Expiry & Redistribution Tracker</h3>
                    <div className="flex flex-wrap items-center gap-2">
                      <Filter className="w-3.5 h-3.5 text-slate-400" />
                      {["All", "EXPIRED", "EXPIRING_SOON", "NOT_EXPIRED", "Available for Redistribution"].map((filter) => (
                        <button key={filter} onClick={() => setExpiryFilter(filter)} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase tracking-wider border cursor-pointer transition-colors ${expiryFilter === filter ? "bg-orange-500/10 border-orange-500/30 text-orange-400" : "bg-slate-950/40 border-slate-900 text-slate-400 hover:text-slate-200"}`}>{filter}</button>
                      ))}
                    </div>
                    {expiryLoading && <p className="text-xs font-mono text-slate-400 animate-pulse py-2">Loading expiry data...</p>}
                    {!expiryLoading && expiryError && <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2"><AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /><span>{expiryError}</span></div>}
                    {!expiryLoading && !expiryError && expiryData.length === 0 && <p className="text-xs font-mono text-slate-500 text-center py-3 bg-slate-900/40 rounded-xl border border-slate-800">No batch expiry data available.</p>}
                    {!expiryLoading && !expiryError && expiryData.length > 0 && (() => {
                      const filtered = expiryData.filter((item) => {
                        if (expiryFilter === "All") return true;
                        if (expiryFilter === "EXPIRED") return item.expiry_status === "EXPIRED";
                        if (expiryFilter === "EXPIRING_SOON") return item.expiry_status === "EXPIRING_SOON";
                        if (expiryFilter === "NOT_EXPIRED") return item.expiry_status === "NOT_EXPIRED";
                        if (expiryFilter === "Available for Redistribution") return item.redistribution_available;
                        return true;
                      });
                      if (filtered.length === 0) return <p className="text-xs font-mono text-slate-500 text-center py-3 bg-slate-900/40 rounded-xl border border-slate-800">No batches match the selected filter.</p>;
                      return <div className="space-y-2">{filtered.map((item) => (
                        <div key={item.batch_id} className="p-3.5 bg-slate-950/40 border border-slate-900 rounded-xl flex flex-col gap-2">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-3 text-xs"><span className="text-slate-200 font-bold text-sm">{item.medicine_name}</span><span className="text-slate-500 text-[10px]">Batch: {item.batch_number}</span><span className="text-slate-500 text-[10px]">Qty: {item.quantity}</span></div>
                            <span className={`text-[9px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider ${item.expiry_status === "EXPIRED" ? "bg-rose-500/10 text-rose-400 border border-rose-500/20" : item.expiry_status === "EXPIRING_SOON" ? "bg-amber-500/10 text-amber-400 border border-amber-500/20" : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"}`}>{item.expiry_status}</span>
                          </div>
                          <div className="flex flex-wrap items-center gap-4 text-[10px] text-slate-500 font-mono"><span>Expires: {new Date(item.expiration_date).toLocaleDateString()}</span><span>Days remaining: {item.days_remaining}</span><span>Owner: {item.current_owner_name || "—"}</span></div>
                          {item.expiry_status === "EXPIRING_SOON" && <p className="text-[10px] text-amber-300">Expires in {item.days_remaining} days — {new Date(item.expiration_date).toLocaleDateString()}</p>}
                          {item.expiry_status === "EXPIRED" && <p className="text-[10px] text-rose-400 font-bold">Expired — Redistribution unavailable</p>}
                          {item.redistribution_available && item.expiry_status !== "EXPIRED" && <span className="text-[10px] text-emerald-400 font-bold">Available for Redistribution</span>}
                        </div>
                      ))}</div>;
                    })()}
                  </div>
                )}
              </motion.div>
            )}

            {activeSubTab === "tracking" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="space-y-4">
                <div className="flex gap-2 border-b border-orange-950/40 pb-2">
                  <button onClick={() => setTrackingSub("telemetry")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${trackingSub==="telemetry"?"bg-orange-500/10 text-orange-400 border-orange-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Telemetry</button>
                  <button onClick={() => setTrackingSub("spoilage")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${trackingSub==="spoilage"?"bg-red-500/10 text-red-400 border-red-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Spoilage Prediction</button>
                  <button onClick={() => setTrackingSub("alerts")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${trackingSub==="alerts"?"bg-rose-500/10 text-rose-400 border-rose-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Cold Chain Alerts</button>
                </div>
                {trackingSub === "telemetry" && <div className="border border-orange-950/30 rounded-2xl p-0">{contentRenderer("tracking")}</div>}
                {trackingSub === "spoilage" && (
                  <div className="bg-[#061224] border border-orange-950 rounded-2xl p-5 space-y-4 font-mono">
                    <h3 className="text-xs font-bold text-slate-300 uppercase border-b border-orange-950 pb-2 flex items-center gap-1.5"><AlertOctagon className="w-4 h-4 text-red-400" /> Spoilage Prediction</h3>
                    <p className="text-[10px] text-amber-400 font-mono uppercase tracking-wider">EXPERIMENTAL PREDICTION â€“ NOT CONFIRMED MEDICINE SPOILAGE.</p>
                    {!vehiclesLoading && vehicles.length > 0 && <div className="flex flex-wrap items-center gap-2"><span className="text-[10px] text-slate-500 uppercase tracking-wider font-bold">Select Batch:</span>{vehicles.map((veh) => (<button key={veh.batch_id} onClick={() => setSelectedSpoilageBatch(veh.batch_id)} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase tracking-wider border cursor-pointer transition-colors ${selectedSpoilageBatch === veh.batch_id ? "bg-red-500/10 border-red-500/30 text-red-400" : "bg-slate-950/40 border-slate-900 text-slate-400 hover:text-slate-200"}`}>{veh.batch_number}</button>))}</div>}
                    {spoilageLoading && <p className="text-xs font-mono text-slate-400 animate-pulse py-2">Loading spoilage prediction...</p>}
                    {!spoilageLoading && spoilageError && <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2"><AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /><span>{spoilageError}</span></div>}
                    {!spoilageLoading && !spoilageError && !spoilageData && <p className="text-xs font-mono text-slate-500 text-center py-3 bg-slate-900/40 rounded-xl border border-slate-800">Select a batch to view spoilage prediction.</p>}
                    {!spoilageLoading && spoilageData && (() => {
                      const data = spoilageData;
                      const statusColor = data.prediction_status === "HIGH_RISK" ? "text-rose-400 bg-rose-500/10 border-rose-500/20" : data.prediction_status === "MEDIUM_RISK" ? "text-amber-400 bg-amber-500/10 border-amber-500/20" : data.prediction_status === "LOW_RISK" ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" : "text-slate-400 bg-slate-500/10 border-slate-500/20";
                      return <div className="space-y-3"><div className="flex flex-wrap items-center justify-between gap-2"><div><span className="text-slate-200 font-bold text-sm">{data.medicine_name}</span><span className="text-slate-500 text-[10px] block">Batch: {data.batch_number}</span></div><span className={`text-[9px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider border ${statusColor}`}>{data.prediction_status === "NO_DATA" ? "NO DATA" : data.prediction_label}</span></div>{data.data_available ? <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs"><div className="space-y-1"><span className="text-[10px] font-mono text-slate-500 uppercase block">Risk Score</span><span className="text-lg font-bold text-slate-100">{data.risk_score != null ? `${data.risk_score}%` : "N/A"}</span></div><div className="space-y-1"><span className="text-[10px] font-mono text-slate-500 uppercase block">Temperature</span><span className="text-slate-100">{data.latest_temperature != null ? `${Number(data.latest_temperature).toFixed(1)} °C` : "Unavailable"}</span></div><div className="space-y-1"><span className="text-[10px] font-mono text-slate-500 uppercase block">Humidity</span><span className="text-slate-100">{data.latest_humidity != null ? `${Number(data.latest_humidity).toFixed(1)} %` : "Unavailable"}</span></div><div className="space-y-1"><span className="text-[10px] font-mono text-slate-500 uppercase block">Telemetry</span><span className="text-slate-100">{data.total_readings_analyzed} readings</span></div></div> : <p className="text-xs text-slate-400">{data.reason}</p>}{data.data_available && <div className="p-3 bg-slate-950/40 border border-slate-900 rounded-xl"><span className="text-[10px] font-mono text-slate-500 uppercase block mb-1">Prediction Explanation</span><p className="text-xs text-slate-300 leading-relaxed">{data.reason}</p></div>}</div>;
                    })()}
                  </div>
                )}
                {trackingSub === "alerts" && (() => {
                  const criticalAlerts = ccAlerts.filter((a) => a.severity === "Critical" || a.severity === "Emergency");
                  const warningAlerts = ccAlerts.filter((a) => a.severity === "High" || a.severity === "Warning");
                  return <div className="bg-[#06111f] border border-orange-950/60 rounded-3xl p-5 space-y-5"><div className="flex items-center justify-between border-b border-orange-950/40 pb-2.5"><h3 className="text-sm font-mono font-bold text-slate-200 uppercase">Cold Chain Alerts</h3><button type="button" onClick={fetchCcAlerts} className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer" title="Refresh alerts"><RefreshCw className="w-3.5 h-3.5" /></button></div><div className="grid grid-cols-1 sm:grid-cols-2 gap-3"><div className="p-3 bg-rose-950/30 border border-rose-500/20 rounded-xl text-center"><span className="text-[10px] font-mono text-rose-400 font-bold uppercase">Critical</span><p className="text-2xl font-extrabold text-white font-mono">{criticalAlerts.length}</p></div><div className="p-3 bg-amber-950/30 border border-amber-500/20 rounded-xl text-center"><span className="text-[10px] font-mono text-amber-400 font-bold uppercase">Warning</span><p className="text-2xl font-extrabold text-white font-mono">{warningAlerts.length}</p></div></div>{ccAlertsLoading && <p className="text-xs font-mono text-slate-400 animate-pulse text-center py-4">Loading alerts...</p>}{!ccAlertsLoading && ccAlertsError && <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2"><AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /><span>{ccAlertsError}</span></div>}{!ccAlertsLoading && !ccAlertsError && ccAlerts.length === 0 && <div className="text-xs font-mono text-slate-500 py-4 text-center bg-slate-950/40 border border-slate-900 rounded-xl">No active cold chain alerts for batches under your custody.</div>}{!ccAlertsLoading && !ccAlertsError && ccAlerts.length > 0 && <div className="space-y-2 max-h-[500px] overflow-y-auto pr-1">{ccAlerts.map((alert) => (<div key={alert.id} className={`p-3.5 border rounded-xl flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs font-mono ${alert.severity === "Critical" || alert.severity === "Emergency" ? "bg-rose-950/20 border-rose-500/20" : "bg-amber-950/20 border-amber-500/20"}`}><div className="space-y-0.5 flex-1"><div className="flex items-center gap-2"><span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${alert.severity === "Critical" || alert.severity === "Emergency" ? "bg-rose-500/10 text-rose-400 border-rose-500/20" : "bg-amber-500/10 text-amber-400 border-amber-500/20"}`}>{alert.severity}</span><span className="font-bold text-slate-200">{alert.type}</span></div><p className="text-[10px] text-slate-400 leading-relaxed">{alert.message}</p></div><div className="flex items-center gap-2 shrink-0">{alert.status === "Active" && <><button onClick={() => handleCcAcknowledge(alert.id)} className="px-2 py-1 bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Acknowledge</button><button onClick={() => handleCcResolve(alert.id)} className="px-2 py-1 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Resolve</button></>}</div></div>))}</div>}</div>;
                })()}
              </motion.div>
            )}

            {activeSubTab === "reports" && (
              <motion.div key="reports" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="border border-orange-950/30 rounded-2xl p-0">
                {contentRenderer("reports")}
              </motion.div>
            )}

            {activeSubTab === "analytics" && (
              <motion.div
                key="analytics"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="bg-slate-950/40 border border-orange-900/60 rounded-2xl p-4"
              >
                <MedicineAnalytics token={p.token} role={p.user?.role} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Technical Footer */}
        <div className="mt-8 pt-4 border-t border-orange-950 flex flex-col sm:flex-row justify-between items-center gap-3 text-[10px] font-mono text-slate-500">
          <span className="flex items-center gap-1">Validated Transit Node ID: <span className="text-slate-300">{p.user?.id}</span></span>
        </div>

      </div>
    </div>
  );
}