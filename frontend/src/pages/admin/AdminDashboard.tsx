import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Shield,
  Users,
  Key,
  BarChart2,
  Globe,
  FileText,
  Database,
  Cpu,
  Server,
  Activity,
  Download,
  Settings,
  AlertTriangle,
  RefreshCw,
  CheckCircle,
  XCircle,
  Clock,
  Terminal,
  ArrowRight,
  ShieldAlert,
  Fingerprint,
  Pill,
  MapPin,
  Thermometer
} from "lucide-react";

export default function AdminDashboard({ p, sidebarHeader, contentRenderer }: { p: any; sidebarHeader: React.ReactNode; contentRenderer: (tab: string) => React.ReactNode }) {
  const [activeSubTab, setActiveSubTab] = useState<string>("overview");
  const [isRefreshingLogs, setIsRefreshingLogs] = useState(false);

  // Cold Chain Alerts state
  const [ccAlerts, setCcAlerts] = useState<any[]>([]);
  const [ccAlertsLoading, setCcAlertsLoading] = useState(false);
  const [ccAlertsError, setCcAlertsError] = useState<string | null>(null);

  // Cold Chain Overview state
  const [ccOverview, setCcOverview] = useState<any[]>([]);
  const [ccOverviewLoading, setCcOverviewLoading] = useState(false);

  const fetchCcOverview = async () => {
    if (!p.token) return;
    setCcOverviewLoading(true);
    try {
      const res = await fetch("/api/tracking", {
        headers: { "Authorization": `Bearer ${p.token}` }
      });
      if (res.ok) {
        setCcOverview(await res.json());
      }
    } catch {
      // ignore
    } finally {
      setCcOverviewLoading(false);
    }
  };

  useEffect(() => {
    if (p.token && activeSubTab === "cold_chain_overview") {
      fetchCcOverview();
      fetchCcAlerts();
    }
  }, [p.token, activeSubTab]);

  const fetchCcAlerts = async () => {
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
        setCcAlertsError(err.detail || "Failed to load alerts.");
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
    if (p.token && activeSubTab === "iot_alerts") {
      fetchCcAlerts();
    }
  }, [p.token, activeSubTab]);

  // Protected route check for Admin role
  if (!p.user || p.user.role !== "Admin") {
    return (
      <div className="p-8 text-center bg-rose-950/20 border border-rose-500/20 rounded-2xl max-w-lg mx-auto my-12 shadow-2xl">
        <ShieldAlert className="w-16 h-16 text-rose-500 mx-auto mb-4 animate-bounce" />
        <h3 className="text-xl font-bold text-white uppercase tracking-wider font-mono">CRITICAL ERROR: Clearance Denied</h3>
        <p className="text-slate-400 text-xs mt-3 leading-relaxed">
          Your current security token lacks the cryptographic credentials required to access the Admin Console. This event has been recorded on the ledger.
        </p>
      </div>
    );
  }

  const menuItems = [
    { id: "overview", name: "Management Portal", icon: BarChart2, color: "text-blue-400", desc: "System KPIs, onboarding, and logs" },
    { id: "users", name: "User Approval", icon: Users, color: "text-indigo-400", desc: "Manage registered credentials" },
    { id: "medicines", name: "Medicine Approval", icon: Pill, color: "text-emerald-400", desc: "Review manufacturer submissions" },
    { id: "reports", name: "Compliance Reports", icon: FileText, color: "text-amber-400", desc: "Daily & weekly audit reports" },
    { id: "iot_alerts", name: "IoT & Cold Chain Alerts", icon: Cpu, color: "text-teal-400", desc: "Device registry and environmental breaches" },
    { id: "cold_chain_overview", name: "Cold Chain Overview", icon: Thermometer, color: "text-blue-400", desc: "All batches telemetry overview" },
    { id: "explorer", name: "Blockchain Monitor", icon: Globe, color: "text-emerald-400", desc: "Live transaction explorer" },
    { id: "ipfs", name: "IPFS Network Monitor", icon: Database, color: "text-cyan-400", desc: "Secure distributed storage" },
    { id: "analytics", name: "Predictive Redistribution", icon: Cpu, color: "text-rose-400", desc: "AI redistribution & forecasting" },
    { id: "prediction", name: "AI Network Analytics", icon: Cpu, color: "text-amber-400", desc: "Scikit forecasting & alerts" },
    { id: "tracking", name: "Supply Chain Tracking", icon: MapPin, color: "text-cyan-400", desc: "Track batches in transit" }
  ];

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start w-full bg-[#030712] p-2 md:p-6 rounded-3xl border border-slate-900/60 shadow-3xl">
      
      {/* ==================== 1. FUTURISTIC ADMIN CONTROL RAIL (SIDEBAR) ==================== */}
      <div className="xl:col-span-3 flex flex-col gap-4 bg-[#080f1e] border-2 border-blue-950/60 p-5 rounded-3xl w-full shadow-2xl relative overflow-hidden">
        {/* Glow Element */}
        <div className="absolute -top-12 -left-12 w-24 h-24 bg-blue-500/10 rounded-full blur-2xl" />
        
        {sidebarHeader}

        <div className="py-2 border-b border-slate-800 flex items-center gap-3">
          <div className="p-2 bg-blue-500/10 rounded-xl border border-blue-500/20">
            <Fingerprint className="w-5 h-5 text-blue-400 animate-pulse" />
          </div>
          <div>
            <span className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block">Security Status</span>
            <span className="text-white font-extrabold text-xs block tracking-widest font-mono text-blue-400">ADMIN CLEARANCE</span>
          </div>
        </div>

        {/* Sidebar Nav Items */}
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
                  if (item.id === "users") p.setActiveTab("users");
                  else if (item.id === "medicines") p.setActiveTab("medicines");
                  else if (item.id === "explorer") p.setActiveTab("explorer");
                  else if (item.id === "ipfs") p.setActiveTab("ipfs");
                  else if (item.id === "prediction") p.setActiveTab("prediction");
                  else if (item.id === "analytics") p.setActiveTab("analytics");
                  else if (item.id === "reports") p.setActiveTab("reports");
                  else if (item.id === "tracking") p.setActiveTab("tracking");
                  else p.setActiveTab("summary");
                }}
                className={`w-full text-left p-3.5 rounded-2xl text-xs font-bold font-mono uppercase flex flex-col gap-1 transition-all duration-300 border cursor-pointer relative group overflow-hidden ${
                  isTabActive
                    ? "bg-blue-950/40 text-blue-300 border-blue-500/40 shadow-inner"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/40 border-transparent"
                }`}
              >
                {isTabActive && (
                  <motion.div 
                    layoutId="activeAdminIndicator" 
                    className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-blue-400 to-indigo-600" 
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

        {/* Technical Footer Indicator */}
        <div className="mt-4 pt-3 border-t border-slate-800 text-[10px] font-mono text-slate-500 space-y-1.5 bg-slate-950/40 p-3 rounded-2xl">
          <div className="flex justify-between items-center">
            <span className="flex items-center gap-1"><Clock className="w-3 h-3 text-indigo-500" /> SYSTEM LEVEL:</span>
            <span className="text-emerald-400 font-bold">ROOT_S9</span>
          </div>
          <div className="flex justify-between items-center">
            <span>UPTIME RATIO:</span>
            <span className="text-blue-400">ROOT_SECURE</span>
          </div>
        </div>
      </div>

      {/* ==================== 2. MASTER PORTAL DECK ==================== */}
      <div className="xl:col-span-9 bg-[#080d19] border-2 border-slate-900/90 rounded-3xl relative overflow-hidden shadow-2xl p-4 md:p-6 min-h-[640px] w-full flex flex-col justify-between">
        
        {/* Holographic Header Deco */}
        <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-blue-500 via-indigo-500 to-cyan-500" />
        
        <div className="flex-grow space-y-6">
          {/* Main Top Header Bar */}
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center border-b border-slate-900 pb-5 gap-3">
            <div>
              <h2 className="text-xl font-mono font-bold text-white tracking-widest uppercase flex items-center gap-2">
                <Shield className="w-5 h-5 text-blue-500 animate-pulse" />
                {menuItems.find(m => m.id === activeSubTab)?.name}
              </h2>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Authorization Terminal Code: <span className="text-blue-400">ADMIN-SYS-992-SECURE</span>
              </p>
            </div>
            <div className="flex items-center gap-3">
              <span className="px-3 py-1.5 text-[9px] bg-blue-500/10 text-blue-400 border border-blue-500/30 rounded-lg font-mono font-bold uppercase tracking-wider flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-ping" /> GAMP5 PROTOCOL ACTIVE
              </span>
            </div>
          </div>

          {/* SUB-TABS ROUTING */}
          <AnimatePresence mode="wait">
            {activeSubTab === "overview" && (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="space-y-6"
              >
                {/* 4-Column Grid Analytics cards */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <div className="bg-[#0b1424] border border-blue-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-blue-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <Database className="w-14 h-14 text-blue-400" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Total SQL Batches</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.total_batches ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-emerald-400 font-bold">● ACTIVE</span> in sqlite cluster
                    </div>
                  </div>
                  <div className="bg-[#0b1424] border border-blue-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-indigo-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <Activity className="w-14 h-14 text-indigo-400" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Telemetry Logs</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.total_telemetry_points ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-emerald-400 font-bold">● ONLINE</span> streaming feeds
                    </div>
                  </div>
                  <div className="bg-[#0b1424] border border-blue-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-rose-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <AlertTriangle className="w-14 h-14 text-rose-500" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Active Alerts</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.active_alerts_count ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-rose-400 font-bold">▲ RESOLUTION</span> action required
                    </div>
                  </div>
                  <div className="bg-[#0b1424] border border-blue-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-purple-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <Users className="w-14 h-14 text-purple-400" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Registered Operators</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.usersList?.length ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-emerald-400 font-bold">● VALIDATED</span> user profiles
                    </div>
                  </div>
                </div>

                {/* IoT & Cold Chain Summary Cards */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <div className="bg-[#0b1424] border border-teal-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-teal-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <Cpu className="w-14 h-14 text-teal-400" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Registered Devices</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.registered_iot_devices ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-teal-400 font-bold">● TRACKED</span> in fleet
                    </div>
                  </div>
                  <div className="bg-[#0b1424] border border-emerald-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-emerald-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <Activity className="w-14 h-14 text-emerald-400" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Online Devices</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.online_iot_devices ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-emerald-400 font-bold">● ACTIVE</span> reporting
                    </div>
                  </div>
                  <div className="bg-[#0b1424] border border-rose-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-rose-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <AlertTriangle className="w-14 h-14 text-rose-500" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Active Alerts</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.active_alerts_count ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-rose-400 font-bold">▲ RESOLUTION</span> action required
                    </div>
                  </div>
                  <div className="bg-[#0b1424] border border-amber-950/55 p-4 rounded-2xl relative overflow-hidden group hover:border-amber-500/30 transition-all duration-300">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:scale-110 transition-transform">
                      <ShieldAlert className="w-14 h-14 text-amber-500" />
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Unsafe Batches</span>
                    <p className="text-2xl font-extrabold text-white mt-1.5 font-mono">{p.summary?.unsafe_batches_count ?? 0}</p>
                    <div className="mt-2 text-[10px] text-slate-500 font-mono flex items-center gap-1">
                      <span className="text-amber-400 font-bold">● FLAGGED</span> for review
                    </div>
                  </div>
                </div>

                {/* Sub-grid: Approvals Deck & Server health logs */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  
                  {/* Approvals Deck — live data from GET /api/admin/summary + /api/admin/registrations */}
                  <div className="bg-[#09111f] border border-slate-900 rounded-2xl p-5 relative overflow-hidden">
                    <div className="absolute top-0 right-0 bg-blue-500/5 px-3 py-1.5 text-[9px] font-mono font-bold text-slate-500 rounded-bl-xl border-l border-b border-slate-900/60 uppercase">
                      SYS_PROVISIONING
                    </div>
                    <div className="flex justify-between items-center mb-4 border-b border-slate-900 pb-2.5">
                      <h3 className="text-xs font-mono font-bold text-slate-300 uppercase tracking-wider">
                        Organization Onboarding Approvals
                      </h3>
                    </div>

                    {/* Live summary counts */}
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 mb-4">
                      <div className="p-2.5 bg-slate-950/60 rounded-xl border border-slate-900/70">
                        <span className="text-[9px] font-mono text-slate-500 uppercase block">Pending</span>
                        <span className="text-lg font-extrabold text-amber-400 font-mono">{p.adminRegSummary?.pending ?? 0}</span>
                      </div>
                      <div className="p-2.5 bg-slate-950/60 rounded-xl border border-slate-900/70">
                        <span className="text-[9px] font-mono text-slate-500 uppercase block">Approved Mfr</span>
                        <span className="text-lg font-extrabold text-emerald-400 font-mono">{p.adminRegSummary?.approved_manufacturers ?? 0}</span>
                      </div>
                      <div className="p-2.5 bg-slate-950/60 rounded-xl border border-slate-900/70">
                        <span className="text-[9px] font-mono text-slate-500 uppercase block">Approved Hosp</span>
                        <span className="text-lg font-extrabold text-blue-400 font-mono">{p.adminRegSummary?.approved_hospitals ?? 0}</span>
                      </div>
                      <div className="p-2.5 bg-slate-950/60 rounded-xl border border-slate-900/70">
                        <span className="text-[9px] font-mono text-slate-500 uppercase block">Rejected</span>
                        <span className="text-lg font-extrabold text-rose-400 font-mono">{p.adminRegSummary?.rejected ?? 0}</span>
                      </div>
                      <div className="p-2.5 bg-slate-950/60 rounded-xl border border-slate-900/70">
                        <span className="text-[9px] font-mono text-slate-500 uppercase block">Suspended</span>
                        <span className="text-lg font-extrabold text-orange-400 font-mono">{p.adminRegSummary?.suspended ?? 0}</span>
                      </div>
                    </div>

                    {/* Live pending registration preview */}
                    <div className="space-y-3 max-h-[220px] overflow-y-auto pr-1">
                      {(p.pendingRegistrations && p.pendingRegistrations.length > 0) ? (
                        p.pendingRegistrations.map((reg: any) => (
                          <div key={reg.id} className="p-3 bg-slate-950/60 rounded-xl border border-slate-900/70 flex justify-between items-start text-xs">
                            <div>
                              <span className="font-bold text-slate-200 block">{reg.organization_name || reg.username}</span>
                              <span className="text-[10px] text-slate-500 font-mono">Role: {reg.role}{reg.license_number ? ` | Lic: ${reg.license_number}` : ""}</span>
                              {reg.created_at && (
                                <span className="text-[9px] text-slate-600 font-mono block mt-0.5">{new Date(reg.created_at).toLocaleString()}</span>
                              )}
                            </div>
                            <span className="px-2 py-1 text-[9px] font-bold text-amber-400 bg-amber-500/10 border border-amber-500/20 rounded font-mono shrink-0">
                              PENDING
                            </span>
                          </div>
                        ))
                      ) : (
                        <div className="p-3 bg-slate-950/30 rounded-xl border border-dashed border-slate-800 text-center py-5">
                          <p className="text-[11px] font-mono text-slate-500 uppercase">No pending registration approvals.</p>
                        </div>
                      )}
                    </div>

                    {/* Review Registrations action */}
                    <div className="mt-4 pt-3 border-t border-slate-900">
                      <button
                        onClick={() => p.setActiveTab("users")}
                        className="w-full py-2 bg-blue-900/40 hover:bg-blue-800/40 border border-blue-500/30 text-blue-300 rounded-xl text-[10px] font-mono font-bold uppercase tracking-wider flex items-center justify-center gap-1.5 transition-all cursor-pointer"
                      >
                        <ArrowRight className="w-3.5 h-3.5" />
                        Review Registrations
                      </button>
                    </div>
                  </div>

                </div>

                {/* Secure Cryptographic Logs Block */}
                <div className="bg-[#08101d] border border-slate-900 rounded-2xl p-5">
                  <div className="flex justify-between items-center mb-3.5 border-b border-slate-900 pb-2">
                    <h3 className="text-xs font-mono font-bold text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                      <Activity className="w-4 h-4 text-blue-400" /> Cryptographic Ledger Audit Trail Sweep
                    </h3>
                    <button 
                      onClick={() => {
                        setIsRefreshingLogs(true);
                        p.fetchAuditLogs?.();
                        setTimeout(() => setIsRefreshingLogs(false), 800);
                      }} 
                      className="text-[10px] text-blue-400 flex items-center gap-1.5 font-mono hover:text-blue-300 cursor-pointer"
                    >
                      <RefreshCw className={`w-3 h-3 ${isRefreshingLogs ? "animate-spin" : ""}`} /> Sync audit trail
                    </button>
                  </div>
                  <div className="max-h-[190px] overflow-y-auto space-y-2 font-mono text-[10px] text-slate-400 pr-1 scrollbar-thin">
                    {p.auditLogs && p.auditLogs.length > 0 ? (
                      p.auditLogs.slice(0, 6).map((log: any) => (
                        <div key={log.id} className="p-2.5 bg-[#0b1527] border border-slate-900 rounded-xl flex justify-between items-center hover:bg-slate-900/30 transition-colors">
                          <div className="flex items-center gap-2">
                            <span className="text-blue-400 font-bold">[{log.action}]</span>
                            <span className="text-slate-300 max-w-[280px] sm:max-w-[420px] truncate">{log.new_value || "State updated"}</span>
                          </div>
                          <span className="text-[9px] text-slate-600 shrink-0">{new Date(log.timestamp).toLocaleTimeString()} UTC</span>
                        </div>
                      ))
                    ) : (
                      <p className="text-center text-slate-600 py-6">No audit records synced in this security session.</p>
                    )}
                  </div>
                </div>
              </motion.div>
            )}

            {activeSubTab === "cold_chain_overview" && (() => {
              const unsafeBatches = ccOverview.filter((b: any) => b.cold_chain_status === "UNSAFE");
              const safeBatches = ccOverview.filter((b: any) => b.cold_chain_status === "SAFE");
              return (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="bg-[#080d19] border border-slate-900 rounded-3xl p-5 space-y-5"
                >
                  <div className="flex items-center justify-between border-b border-slate-900 pb-2.5">
                    <h3 className="text-sm font-mono font-bold text-slate-200 uppercase">
                      Cold Chain Overview
                    </h3>
                    <button
                      type="button"
                      onClick={fetchCcOverview}
                      className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-lg transition-all cursor-pointer"
                      title="Refresh overview"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${ccOverviewLoading ? "animate-spin" : ""}`} />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="p-3 bg-emerald-950/30 border border-emerald-500/20 rounded-xl text-center">
                      <span className="text-[10px] font-mono text-emerald-400 font-bold uppercase">Safe Batches</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{safeBatches.length}</p>
                    </div>
                    <div className="p-3 bg-rose-950/30 border border-rose-500/20 rounded-xl text-center">
                      <span className="text-[10px] font-mono text-rose-400 font-bold uppercase">Unsafe Batches</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{unsafeBatches.length}</p>
                    </div>
                    <div className="p-3 bg-slate-950/30 border border-slate-700 rounded-xl text-center">
                      <span className="text-[10px] font-mono text-slate-400 font-bold uppercase">Total Tracked</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{ccOverview.length}</p>
                    </div>
                   </div>

                   {(() => {
                     const totalReadings = ccOverview.reduce((sum: number, b: any) => sum + (b.total_telemetry_readings || 0), 0);
                     const sortedByTimestamp = [...ccOverview]
                       .filter((b: any) => b.latest_telemetry?.timestamp)
                       .sort((a: any, b: any) => new Date(b.latest_telemetry.timestamp).getTime() - new Date(a.latest_telemetry.timestamp).getTime());
                     const latestBatch = sortedByTimestamp[0];
                     const latestTemp = latestBatch?.latest_telemetry?.temperature != null ? `${Number(latestBatch.latest_telemetry.temperature).toFixed(1)} °C` : "N/A";
                     const latestHum = latestBatch?.latest_telemetry?.humidity != null ? `${Number(latestBatch.latest_telemetry.humidity).toFixed(1)} %` : "N/A";
                     const hasGps = ccOverview.some((b: any) => b.latest_telemetry?.gps?.latitude != null && b.latest_telemetry?.gps?.longitude != null);
                     const overallStatus = unsafeBatches.length > 0 ? "UNSAFE" : "SAFE";
                     return (
                       <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                         <div className="p-3 bg-blue-950/30 border border-blue-500/20 rounded-xl text-center">
                           <span className="text-[10px] font-mono text-blue-400 font-bold uppercase">Total Telemetry Readings</span>
                           <p className="text-2xl font-extrabold text-white font-mono">{totalReadings}</p>
                         </div>
                         <div className="p-3 bg-amber-950/30 border border-amber-500/20 rounded-xl text-center">
                           <span className="text-[10px] font-mono text-amber-400 font-bold uppercase">Latest Temperature</span>
                           <p className="text-2xl font-extrabold text-white font-mono">{latestTemp}</p>
                         </div>
                         <div className="p-3 bg-cyan-950/30 border border-cyan-500/20 rounded-xl text-center">
                           <span className="text-[10px] font-mono text-cyan-400 font-bold uppercase">Latest Humidity</span>
                           <p className="text-2xl font-extrabold text-white font-mono">{latestHum}</p>
                         </div>
                         <div className="p-3 bg-slate-950/30 border border-slate-700 rounded-xl text-center">
                           <span className="text-[10px] font-mono text-slate-400 font-bold uppercase">Active Cold-Chain Alerts</span>
                           <p className="text-2xl font-extrabold text-white font-mono">{ccAlerts.length}</p>
                         </div>
                         <div className="p-3 bg-slate-950/30 border border-slate-700 rounded-xl text-center">
                           <span className="text-[10px] font-mono text-slate-400 font-bold uppercase">Overall Status</span>
                           <p className={`text-2xl font-extrabold font-mono ${overallStatus === "SAFE" ? "text-emerald-400" : "text-rose-400"}`}>{overallStatus}</p>
                         </div>
                         <div className="p-3 bg-slate-950/30 border border-slate-700 rounded-xl text-center">
                           <span className="text-[10px] font-mono text-slate-400 font-bold uppercase">GPS Availability</span>
                           <p className={`text-2xl font-extrabold font-mono ${hasGps ? "text-emerald-400" : "text-slate-500"}`}>{hasGps ? "AVAILABLE" : "UNAVAILABLE"}</p>
                         </div>
                       </div>
                     );
                   })()}

                   {ccOverviewLoading && (
                    <p className="text-xs font-mono text-slate-400 animate-pulse text-center py-4">Loading overview...</p>
                  )}
                  {!ccOverviewLoading && ccOverview.length === 0 && (
                    <p className="text-xs font-mono text-slate-500 text-center py-4 bg-slate-950/40 border border-slate-900 rounded-xl">
                      No batches available for tracking.
                    </p>
                  )}
                  {!ccOverviewLoading && ccOverview.length > 0 && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs font-mono">
                        <thead>
                          <tr className="border-b border-slate-800 text-slate-500 uppercase text-[10px]">
                            <th className="text-left p-2">Batch</th>
                            <th className="text-left p-2">Medicine</th>
                            <th className="text-left p-2">Temperature</th>
                            <th className="text-left p-2">Humidity</th>
                            <th className="text-left p-2">Limits</th>
                            <th className="text-left p-2">Status</th>
                            <th className="text-left p-2">Violations</th>
                            <th className="text-left p-2">Device</th>
                            <th className="text-left p-2">GPS</th>
                            <th className="text-left p-2">Timestamp</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ccOverview.map((b: any) => {
                            const latest = b.latest_telemetry;
                            const statusColor = b.cold_chain_status === "SAFE"
                              ? "text-emerald-400 border-emerald-500/20"
                              : b.cold_chain_status === "UNSAFE"
                                ? "text-rose-400 border-rose-500/20"
                                : "text-amber-400 border-amber-500/20";
                            const gpsStatus = latest && latest.gps && latest.gps.latitude != null && latest.gps.longitude != null
                              ? `${Number(latest.gps.latitude).toFixed(2)}, ${Number(latest.gps.longitude).toFixed(2)}`
                              : "GPS unavailable";
                            return (
                              <tr key={b.id} className="border-b border-slate-900/50 hover:bg-slate-900/20">
                                <td className="p-2 text-slate-300">{b.batch_number}</td>
                                <td className="p-2 text-slate-300">{b.medicine_name}</td>
                                <td className="p-2 text-slate-300">{latest?.temperature != null ? `${Number(latest.temperature).toFixed(1)} °C` : "—"}</td>
                                <td className="p-2 text-slate-300">{latest?.humidity != null ? `${Number(latest.humidity).toFixed(1)} %` : "—"}</td>
                                <td className="p-2 text-slate-400">{b.allowed_temperature || "N/A"} / {b.allowed_humidity || "N/A"}</td>
                                <td className="p-2">
                                  <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${statusColor}`}>{b.cold_chain_status || "N/A"}</span>
                                </td>
                                <td className="p-2 text-slate-300">{b.violation_count ?? "—"}</td>
                                <td className="p-2 text-slate-300">{latest?.device_id || "—"}</td>
                                <td className="p-2 text-slate-300">{gpsStatus}</td>
                                <td className="p-2 text-slate-500">{latest?.timestamp ? new Date(latest.timestamp).toLocaleString() : "—"}</td>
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

            {activeSubTab === "iot_alerts" && (() => {
              const criticalAlerts = ccAlerts.filter((a: any) => a.severity === "Critical" || a.severity === "Emergency");
              const warningAlerts = ccAlerts.filter((a: any) => a.severity === "High" || a.severity === "Warning");

              return (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="bg-[#080d19] border border-slate-900 rounded-3xl p-5 space-y-5"
                >
                  <div className="flex items-center justify-between border-b border-slate-900 pb-2.5">
                    <h3 className="text-sm font-mono font-bold text-slate-200 uppercase">
                      IoT & Cold Chain Alerts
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
                      <span className="text-[10px] font-mono text-slate-400 font-bold uppercase">Total Active</span>
                      <p className="text-2xl font-extrabold text-white font-mono">{ccAlerts.length}</p>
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
                      No active cold chain alerts in the system.
                    </div>
                  )}
                  {!ccAlertsLoading && !ccAlertsError && ccAlerts.length > 0 && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs font-mono">
                        <thead>
                          <tr className="border-b border-slate-800 text-slate-500 uppercase text-[10px]">
                            <th className="text-left p-2">Severity</th>
                            <th className="text-left p-2">Device</th>
                            <th className="text-left p-2">Batch</th>
                            <th className="text-left p-2">Medicine</th>
                            <th className="text-left p-2">Temperature</th>
                            <th className="text-left p-2">Humidity</th>
                            <th className="text-left p-2">Time</th>
                            <th className="text-left p-2">Status</th>
                            <th className="text-left p-2">Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ccAlerts.map((alert: any) => (
                            <tr key={alert.id} className="border-b border-slate-900/50 hover:bg-slate-900/20">
                              <td className="p-2">
                                <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${
                                  alert.severity === "Critical" || alert.severity === "Emergency"
                                    ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                    : alert.severity === "High" || alert.severity === "Warning"
                                      ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                                      : "bg-slate-500/10 text-slate-400 border-slate-500/20"
                                }`}>{alert.severity}</span>
                              </td>
                              <td className="p-2 text-slate-300">{alert.device_id || "—"}</td>
                              <td className="p-2 text-slate-300">{alert.batch_id || "—"}</td>
                              <td className="p-2 text-slate-300">{alert.medicine_name || "—"}</td>
                              <td className="p-2 text-slate-300">{alert.temperature != null ? `${alert.temperature}°C` : "—"}</td>
                              <td className="p-2 text-slate-300">{alert.humidity != null ? `${alert.humidity}%` : "—"}</td>
                              <td className="p-2 text-slate-500">{new Date(alert.timestamp).toLocaleString()}</td>
                              <td className="p-2">
                                <span className={`text-[9px] font-bold px-2 py-1 rounded border ${
                                  alert.status === "Active"
                                    ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                    : alert.status === "Acknowledged"
                                      ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                                      : "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                                }`}>{alert.status}</span>
                              </td>
                              <td className="p-2">
                                {alert.status === "Active" && (
                                  <div className="flex items-center gap-1">
                                    <button onClick={() => handleCcAcknowledge(alert.id)} className="px-2 py-1 bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Ack</button>
                                    <button onClick={() => handleCcResolve(alert.id)} className="px-2 py-1 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 rounded text-[9px] font-bold uppercase cursor-pointer">Resolve</button>
                                  </div>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </motion.div>
              );
            })()}

            {/* IF ACTIVE_SUBTAB MATCHES MOUNTED SUB-PAGES */}
            {activeSubTab !== "overview" && (
              <motion.div
                key={activeSubTab}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="space-y-4"
              >
                {contentRenderer(activeSubTab)}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Technical Footer Area */}
        <div className="mt-8 pt-4 border-t border-slate-900 flex flex-col sm:flex-row justify-between items-center gap-3 text-[10px] font-mono text-slate-500">
          <span className="flex items-center gap-1">Validated Operator ID: <span className="text-slate-300">{p.user?.id}</span></span>
          <span className="text-right">Cybersecurity Enclave: FIPS 140-3 LEVEL 4</span>
        </div>

      </div>
    </div>
  );
}
