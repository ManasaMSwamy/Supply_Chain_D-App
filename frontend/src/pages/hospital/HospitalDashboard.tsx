import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import MedicineAnalytics from "../../components/MedicineAnalytics";
import {
  Activity,
  CheckSquare,
  FileText,
  AlertTriangle,
  Bed,
  Bot,
  Check,
  RefreshCw,
  Printer,
  FileSpreadsheet,
  Info,
  Calendar,
  Clock,
  Truck,
  Pill,
  BarChart3
} from "lucide-react";
import MedicineAssistant from "../../components/MedicineAssistant";

export default function HospitalDashboard({ p, sidebarHeader, contentRenderer }: { p: any; sidebarHeader: React.ReactNode; contentRenderer: (tab: string) => React.ReactNode }) {
  const [activeSubTab, setActiveSubTab] = useState<string>("receive");
  const [reportsSub, setReportsSub] = useState<string>("reports");

  useEffect(() => {
    if (activeSubTab === "reports") {
      p.fetchReportData(p.selectedReportType);
    }
  }, [activeSubTab]);

  // Protected route check for Hospital role
  if (!p.user || p.user.role !== "Hospital") {
    return (
      <div className="p-8 text-center bg-rose-950/20 border border-rose-500/20 rounded-2xl max-w-lg mx-auto my-12 shadow-2xl">
        <AlertTriangle className="w-16 h-16 text-rose-500 mx-auto mb-4 animate-bounce" />
        <h3 className="text-xl font-bold text-white uppercase tracking-wider font-mono">CRITICAL ERROR: Authorization Denied</h3>
        <p className="text-slate-400 text-xs mt-3 leading-relaxed">
          Your current security token lacks verified Hospital level credentials. Access to patient dose allocators, ward emergency vaults, and recall alarms is blocked.
        </p>
      </div>
    );
  }

  const menuItems = [
    { id: "receive", name: "Receive & Usage", icon: CheckSquare, color: "text-blue-400", desc: "Receive shipments and log dose usage" },
    { id: "usage", name: "Dose Usage Logbook", icon: Activity, color: "text-indigo-400", desc: "Submit patient vial consumption" },
    { id: "analytics", name: "Medicine Analytics", icon: BarChart3, color: "text-lime-400", desc: "Batch-wise stock, telemetry, expiry & spoilage trends" },
    { id: "reports", name: "Reports & Assistant", icon: FileText, color: "text-amber-400", desc: "Clinical reports and medicine assistant" }
  ];

  const selectReportType = (reportType: "daily" | "weekly" | "monthly" | "shipments" | "medicines") => {
    p.setSelectedReportType(reportType);
    p.fetchReportData(reportType);
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start w-full bg-[#05020a] p-2 md:p-6 rounded-3xl border border-rose-950/80 shadow-3xl font-sans">
      {/* ==================== 1. ICU MEDICAL MONITOR RAIL (SIDEBAR) ==================== */}
      <div className="xl:col-span-3 flex flex-col gap-4 bg-[#120716] border-2 border-rose-950 p-5 rounded-3xl w-full shadow-2xl relative overflow-hidden">
        {/* Glow decoration */}
        <div className="absolute -bottom-10 -right-10 w-24 h-24 bg-rose-500/10 rounded-full blur-2xl" />
        
        {sidebarHeader}

        <div className="py-2 border-b border-rose-950/40 flex items-center gap-3">
          <div className="p-2 bg-rose-500/10 rounded-xl border border-rose-500/20">
            <Activity className="w-5 h-5 text-rose-400 animate-pulse" />
          </div>
          <div>
            <span className="text-[9px] font-mono uppercase tracking-wider text-slate-500 font-bold block">Clinical Operator</span>
            <span className="text-white font-extrabold text-xs block tracking-widest font-mono text-rose-400">CLINIC_TERMINAL</span>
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
                  p.setActiveTab("hospital");
                }}
                className={`w-full text-left p-3.5 rounded-2xl text-xs font-bold font-mono uppercase flex flex-col gap-1 transition-all duration-300 border cursor-pointer relative group overflow-hidden ${
                  isTabActive
                    ? "bg-rose-950/40 text-rose-300 border-rose-500/40 shadow-inner"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/40 border-transparent"
                }`}
              >
                {isTabActive && (
                  <motion.div 
                    layoutId="activeHospitalIndicator" 
                    className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-rose-500 to-indigo-600" 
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

      {/* ==================== 2. CLINICAL EMERGENCY DESK (CONTENT) ==================== */}
      <div className="xl:col-span-9 bg-[#0d0413] border-2 border-rose-950 rounded-3xl relative overflow-hidden shadow-2xl p-4 md:p-6 min-h-[640px] w-full flex flex-col justify-between">
        
        {/* Glow top border */}
        <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-rose-500 via-indigo-500 to-cyan-500" />
        
        <div className="flex-grow space-y-6">
          {/* Main Top Header Bar */}
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center border-b border-rose-950/40 pb-5 gap-3">
            <div>
              <h2 className="text-xl font-mono font-bold text-white tracking-widest uppercase flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-rose-500 animate-ping" />
                {menuItems.find(m => m.id === activeSubTab)?.name}
              </h2>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Hospital Node ID: <span className="text-rose-400">{p.user?.id}</span>
              </p>
            </div>
          </div>

          <AnimatePresence mode="wait">
            {activeSubTab === "receive" && (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="space-y-6"
              >
                {/* Clinical Ward Info Bar */}
                <div className="bg-[#12051c] p-4 rounded-2xl border border-rose-950 text-xs font-mono">
                  <span className="text-slate-400 font-bold block mb-2 uppercase tracking-wider flex items-center gap-1.5">
                    <Bed className="w-4 h-4 text-rose-400 animate-pulse" /> Ward Handover Verification & Receipt
                  </span>
                  <p className="text-slate-300 leading-relaxed">
                    Log and authorize incoming lot consignments dispatched from transport hubs. Confirm physical temperatures and match on-chain cryptographic proofs directly inside the Hospital Ward registry below.
                  </p>
                </div>

                {/* Render actual sub-tab form elements from parent */}
                <div className="border border-rose-950/30 rounded-2xl p-0">
                  {contentRenderer("hospital")}
                </div>
              </motion.div>
            )}

            {activeSubTab === "usage" && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="bg-[#100318] border border-rose-950 rounded-2xl p-5 space-y-4 font-mono"
              >
                <h3 className="text-xs font-bold text-slate-300 uppercase border-b border-rose-950 pb-2">Record Medicine/Dose Usage</h3>
                <form onSubmit={(e) => p.handleRecordHospitalUsage(e as any)} className="space-y-4">
                  <div>
                    <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Select In-Stock Lot</label>
                    <select
                      value={p.hospitalUsageForm.batch_id}
                      onChange={e => p.setHospitalUsageForm({ ...p.hospitalUsageForm, batch_id: e.target.value })}
                      className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-cyan-500 outline-none cursor-pointer font-mono"
                      required
                    >
                      <option value="">-- Choose batch --</option>
                      {p.batches.filter((b: any) => b.current_owner_id === p.user?.id && b.status === "Delivered").map((b: any) => (
                        <option key={b.id} value={b.id}>{b.batch_number} ({b.quantity} available) - {b.medicine?.name}</option>
                      ))}
                    </select>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Quantity</label>
                      <input
                        type="number"
                        min="1"
                        value={p.hospitalUsageForm.amount}
                        onChange={e => p.setHospitalUsageForm({ ...p.hospitalUsageForm, amount: parseInt(e.target.value) || 1 })}
                        className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-cyan-500 outline-none font-mono"
                        required
                      />
                    </div>
                    <div>
                      <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Patient ID / EHR</label>
                      <input
                        type="text"
                        value={p.hospitalUsageForm.patient_id}
                        onChange={e => p.setHospitalUsageForm({ ...p.hospitalUsageForm, patient_id: e.target.value })}
                        placeholder="EHR-7819"
                        className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-cyan-500 outline-none font-mono"
                        required
                      />
                    </div>
                  </div>
                  <div>
                    <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Usage Purpose / Details</label>
                    <input
                      type="text"
                      value={p.hospitalUsageForm.purpose}
                      onChange={e => p.setHospitalUsageForm({ ...p.hospitalUsageForm, purpose: e.target.value })}
                      placeholder="Clinical Dose Administration"
                      className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-cyan-500 outline-none font-mono"
                      required
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={p.actionLoading}
                    className="w-full py-2 bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer shadow-lg shadow-cyan-500/10"
                  >
                    <Check className="w-3.5 h-3.5" />
                    Log Doses Usage
                  </button>
                </form>
              </motion.div>
            )}

            {activeSubTab === "reports" && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
                <div className="flex gap-2 border-b border-rose-900/40 pb-2">
                  <button onClick={() => setReportsSub("reports")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${reportsSub==="reports"?"bg-amber-500/10 text-amber-400 border-amber-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Clinical Reports</button>
                  <button onClick={() => setReportsSub("assistant")} className={`px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono uppercase border cursor-pointer ${reportsSub==="assistant"?"bg-emerald-500/10 text-emerald-400 border-emerald-500/20":"text-slate-400 border-transparent hover:bg-slate-900/40"}`}>Medicine Assistant</button>
                </div>
                {reportsSub === "assistant" ? (
                  <MedicineAssistant token={p.token} role="Hospital" />
                ) : (
                  <div className="space-y-6">
                    <div className="bg-[#12051c] p-4 rounded-2xl border border-rose-950 text-xs font-mono">
                      <span className="text-slate-400 font-bold block mb-2 uppercase tracking-wider flex items-center gap-1.5"><FileText className="w-4 h-4 text-amber-400" /> Clinical Reports & Compliance Audit</span>
                      <p className="text-slate-300 leading-relaxed">Access system-wide audit and compliance reports. Filter by daily, weekly, monthly, shipment, or medicine inventory summaries.</p>
                    </div>
                    <div className="border border-rose-950/30 rounded-2xl p-0">{contentRenderer("reports")}</div>
                  </div>
                )}
              </motion.div>
            )}

            {activeSubTab === "analytics" && (
              <motion.div
                key="analytics"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="bg-slate-950/40 border border-rose-900/60 rounded-2xl p-4"
              >
                <MedicineAnalytics token={p.token} role={p.user?.role} />
              </motion.div>
            )}

            {activeSubTab !== "receive" && activeSubTab !== "usage" && activeSubTab !== "reports" && activeSubTab !== "analytics" && (
              <motion.div key={activeSubTab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                {contentRenderer(activeSubTab)}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Technical Footer */}
        <div className="mt-8 pt-4 border-t border-rose-950/40 flex flex-col sm:flex-row justify-between items-center gap-3 text-[10px] font-mono text-slate-500">
          <span className="flex items-center gap-1">Hospital User ID: <span className="text-slate-300">{p.user?.id}</span></span>
        </div>

      </div>
    </div>
  );
}
