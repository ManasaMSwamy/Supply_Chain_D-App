import React, { useState, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Pill,
  ShieldCheck,
  Stethoscope,
  FlaskConical,
  Thermometer,
  Droplets,
  Image,
  FileText,
  Building2,
  CheckCircle,
  XCircle,
  RefreshCw,
  Eye,
  X,
  AlertTriangle,
  Clock,
  Filter,
  BadgeCheck,
  Ban,
Calendar,
  Package,
  Lock,
} from "lucide-react";
import type {
  AdminMedicine,
  AdminMedicineSummary,
} from "../../../../src/types";

type StatusFilter = "All" | "Pending" | "Approved" | "Rejected";

interface MedicineApprovalCenterProps {
  token: string;
  fetchAdminMedicineSummary: () => Promise<AdminMedicineSummary | null>;
  fetchAdminMedicines: (status?: string) => Promise<AdminMedicine[]>;
  fetchAdminMedicineDetail: (id: string) => Promise<AdminMedicine | null>;
  fetchAdminMedicineDocument: (id: string) => Promise<{ packaging_image?: string | null; license_image?: string | null; image_data?: string | null } | null>;
  approveAdminMedicine: (id: string) => Promise<{ ok: boolean; data?: AdminMedicine; error?: string }>;
  rejectAdminMedicine: (id: string, reason: string) => Promise<{ ok: boolean; data?: AdminMedicine; error?: string }>;
}

const STATUS_FILTERS: StatusFilter[] = ["All", "Pending", "Approved", "Rejected"];

function statusBadgeClass(status: string): string {
  switch (status) {
    case "Pending":
      return "bg-amber-500/10 text-amber-400 border-amber-500/20";
    case "Approved":
      return "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
    case "Rejected":
      return "bg-rose-500/10 text-rose-400 border-rose-500/20";
    default:
      return "bg-slate-500/10 text-slate-400 border-slate-500/20";
  }
}

function formatDate(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function MedicineApprovalCenter({
  token,
  fetchAdminMedicineSummary,
  fetchAdminMedicines,
  fetchAdminMedicineDetail,
  fetchAdminMedicineDocument,
  approveAdminMedicine,
  rejectAdminMedicine,
}: MedicineApprovalCenterProps) {
  const [summary, setSummary] = useState<AdminMedicineSummary | null>(null);
  const [medicines, setMedicines] = useState<AdminMedicine[]>([]);
  const [filter, setFilter] = useState<StatusFilter>("Pending");
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [selected, setSelected] = useState<AdminMedicine | null>(null);
  const [showRejectDialog, setShowRejectDialog] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [docData, setDocData] = useState<{ packaging_image?: string | null; license_image?: string | null; image_data?: string | null } | null>(null);
  const [showDocs, setShowDocs] = useState(false);
  const [docLoading, setDocLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setLoadError(null);
    try {
      const [sum, meds] = await Promise.all([
        fetchAdminMedicineSummary(),
        fetchAdminMedicines(filter === "All" ? undefined : filter),
      ]);
      setSummary(sum);
      setMedicines(meds);
    } catch (e) {
      console.error("Failed to load medicines:", e);
      setLoadError(e instanceof Error ? e.message : "Failed to load medicines from the backend.");
    } finally {
      setLoading(false);
    }
  }, [token, filter, fetchAdminMedicineSummary, fetchAdminMedicines]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openDetail = async (med: AdminMedicine) => {
    const detail = await fetchAdminMedicineDetail(med.id);
    setSelected(detail ?? med);
    setDocData(null);
    setShowDocs(false);
    setShowRejectDialog(false);
    setRejectReason("");
  };

  const closeDetail = () => {
    setSelected(null);
    setShowRejectDialog(false);
    setRejectReason("");
    setDocData(null);
    setShowDocs(false);
  };

  const refreshAfterAction = async (updated?: AdminMedicine | null) => {
    await loadData();
    if (updated) {
      setSelected(updated);
    } else if (selected) {
      const detail = await fetchAdminMedicineDetail(selected.id);
      if (detail) setSelected(detail);
    }
  };

  const handleApprove = async () => {
    if (!selected) return;
    const confirmed = window.confirm(
      `Approve this medicine submission for "${selected.name}"?`
    );
    if (!confirmed) return;

    setActionLoading(true);
    setFeedback(null);
    const result = await approveAdminMedicine(selected.id);
    setActionLoading(false);

    if (result.ok && result.data) {
      setFeedback({ type: "success", message: `Medicine "${selected.name}" approved.` });
      await refreshAfterAction(result.data);
    } else {
      setFeedback({ type: "error", message: result.error || "Approval failed." });
    }
  };

  const handleReject = async () => {
    if (!selected) return;
    if (!rejectReason.trim()) {
      setFeedback({ type: "error", message: "A rejection reason is required." });
      return;
    }

    setActionLoading(true);
    setFeedback(null);
    const result = await rejectAdminMedicine(selected.id, rejectReason.trim());
    setActionLoading(false);

    if (result.ok && result.data) {
      setFeedback({ type: "success", message: "Medicine submission rejected." });
      setShowRejectDialog(false);
      setRejectReason("");
      await refreshAfterAction(result.data);
    } else {
      setFeedback({ type: "error", message: result.error || "Rejection failed." });
    }
  };

  const handleViewDocs = async () => {
    if (!selected) return;
    setDocLoading(true);
    const data = await fetchAdminMedicineDocument(selected.id);
    setDocLoading(false);
    if (data) {
      setDocData(data);
      setShowDocs(true);
    } else {
      setFeedback({ type: "error", message: "Could not load compliance documents." });
    }
  };

  const isImage = (d?: string | null) => !!d && d.startsWith("data:image/");
  const isPdf = (d?: string | null) => !!d && d.startsWith("data:application/pdf");

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-4 border-b border-slate-900">
        <div>
          <h3 className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
            Admin Medicine Approval Center
          </h3>
          <p className="text-slate-400 text-xs mt-0.5">
            Review, verify compliance, and approve or reject manufacturer medicine submissions.
          </p>
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all flex items-center gap-1.5 text-xs font-mono"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* Feedback */}
      <AnimatePresence>
        {feedback && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className={`p-3 rounded-xl border text-xs font-mono flex items-center gap-2 ${
              feedback.type === "success"
                ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400"
                : "bg-rose-500/10 border-rose-500/20 text-rose-400"
            }`}
          >
            {feedback.type === "success" ? <CheckCircle className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
            {feedback.message}
            <button onClick={() => setFeedback(null)} className="ml-auto opacity-60 hover:opacity-100">
              <X className="w-3.5 h-3.5" />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Summary cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: "Pending", value: summary?.pending ?? 0, icon: Clock, color: "text-amber-400" },
          { label: "Approved", value: summary?.approved ?? 0, icon: CheckCircle, color: "text-emerald-400" },
          { label: "Rejected", value: summary?.rejected ?? 0, icon: XCircle, color: "text-rose-400" },
          { label: "Total", value: summary?.total ?? 0, icon: Pill, color: "text-blue-400" },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="bg-[#0b1424] border border-emerald-950/55 p-4 rounded-2xl">
              <div className="flex items-center gap-2 mb-1">
                <Icon className={`w-4 h-4 ${card.color}`} />
                <span className="text-[10px] font-mono text-slate-500 uppercase tracking-wider">{card.label}</span>
              </div>
              <p className="text-2xl font-extrabold text-white font-mono">{card.value}</p>
            </div>
          );
        })}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <Filter className="w-4 h-4 text-slate-500" />
        {STATUS_FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-lg text-[10px] font-mono font-bold uppercase tracking-wider border transition-all ${
              filter === f
                ? "bg-emerald-950/50 text-emerald-300 border-emerald-500/40"
                : "bg-slate-950/60 text-slate-400 border-slate-800 hover:border-slate-700"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {/* Medicines table */}
      <div className="bg-[#080d1a] border border-slate-900 rounded-2xl overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 font-mono text-xs">Loading medicines...</div>
        ) : loadError ? (
          <div className="p-12 text-center">
            <AlertTriangle className="w-8 h-8 text-rose-400 mx-auto mb-3" />
            <p className="text-rose-400 font-mono text-xs font-bold uppercase tracking-wider mb-1">Failed to load medicines</p>
            <p className="text-slate-500 font-mono text-xs">{loadError}</p>
            <button
              onClick={loadData}
              className="mt-4 px-4 py-2 bg-emerald-900/40 border border-emerald-500/30 text-emerald-300 rounded-lg text-[10px] font-mono font-bold hover:bg-emerald-800/40"
            >
              Retry
            </button>
          </div>
        ) : medicines.length === 0 ? (
          <div className="p-12 text-center text-slate-500 font-mono text-xs">
            No medicines found for filter: {filter}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-900 bg-slate-950/60 text-slate-500 font-mono">
                  <th className="p-4">MEDICINE</th>
                  <th className="p-4">MANUFACTURER</th>
                  <th className="p-4">COMPOSITION</th>
                  <th className="p-4">STORAGE</th>
                  <th className="p-4">LICENSE</th>
                  <th className="p-4">STATUS</th>
                  <th className="p-4">SUBMITTED</th>
                  <th className="p-4 text-center">ACTION</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-900/50">
                {medicines.map((m) => (
                  <tr key={m.id} className="hover:bg-slate-900/30 transition-colors">
                    <td className="p-4">
                      <div className="flex items-center gap-2.5">
                        {m.image_data ? (
                          <img src={m.image_data} alt={m.name} className="w-9 h-9 rounded-lg border border-slate-800 object-cover bg-slate-950 shrink-0" />
                        ) : (
                          <div className="w-9 h-9 rounded-lg border border-slate-800 bg-slate-950 flex items-center justify-center shrink-0">
                            <Pill className="w-4 h-4 text-slate-600" />
                          </div>
                        )}
                        <div>
                          <span className="font-bold text-slate-200 block">{m.name || "—"}</span>
                          <span className="text-[10px] text-slate-500 font-mono">{m.code || "—"}{m.brand_name ? ` | ${m.brand_name}` : ""}</span>
                        </div>
                      </div>
                    </td>
                    <td className="p-4">
                      <span className="text-slate-300">{m.manufacturer_org || m.manufacturer_name || "—"}</span>
                    </td>
                    <td className="p-4 text-slate-400 max-w-[160px] truncate" title={m.composition || m.description || ""}>
                      {m.composition || m.description || "—"}
                    </td>
                    <td className="p-4">
                      <div className="flex flex-col gap-0.5 font-mono text-[10px]">
                        <span className="text-emerald-400">{m.min_temp}°C – {m.max_temp}°C</span>
                        <span className="text-blue-400">{m.min_humidity}% – {m.max_humidity}%</span>
                      </div>
                    </td>
                    <td className="p-4 font-mono text-slate-400">{m.license_number || "—"}</td>
                    <td className="p-4">
                      <span className={`px-2 py-0.5 text-[10px] font-bold rounded border font-mono ${statusBadgeClass(m.approval_status)}`}>
                        {m.approval_status.toUpperCase()}
                      </span>
                    </td>
                    <td className="p-4 text-slate-500 font-mono text-[10px]">{formatDate(m.submitted_at || m.created_at)}</td>
                    <td className="p-4 text-center">
                      <button
                        onClick={() => openDetail(m)}
                        className="px-3 py-1 bg-emerald-900/40 border border-emerald-500/30 text-emerald-300 rounded-lg text-[10px] font-mono font-bold hover:bg-emerald-800/40"
                      >
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Detail modal */}
      <AnimatePresence>
        {selected && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
            onClick={closeDetail}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="bg-[#080d19] border-2 border-slate-800 rounded-3xl w-full max-w-3xl max-h-[92vh] overflow-y-auto shadow-2xl"
            >
              <div className="sticky top-0 bg-[#080d19] border-b border-slate-900 p-5 flex justify-between items-center z-10 rounded-t-3xl">
                <div>
                  <h4 className="text-sm font-bold text-white font-mono uppercase tracking-wider">
                    Medicine Approval Review
                  </h4>
                  <p className="text-[10px] text-slate-500 font-mono mt-0.5">ID: {selected.id}</p>
                </div>
                <button onClick={closeDetail} className="p-1.5 text-slate-400 hover:text-white rounded-lg">
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="p-5 space-y-5 text-xs">
                {/* MEDICINE INFORMATION */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Pill className="w-3.5 h-3.5" /> Medicine Information
                  </h5>
                  <div className="grid grid-cols-2 gap-3 bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <div><span className="text-slate-500 block text-[10px]">Name</span><span className="text-slate-200 font-bold">{selected.name || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Code / NDC</span><span className="text-slate-200 font-mono">{selected.code || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Generic Name</span><span className="text-slate-200">{selected.generic_name || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Brand Name</span><span className="text-slate-200">{selected.brand_name || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Dosage Form</span><span className="text-slate-200">{selected.dosage_form || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Strength</span><span className="text-slate-200 font-mono">{selected.strength || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Shelf Life</span><span className="text-slate-200">{selected.shelf_life || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Manufacturer</span><span className="text-slate-200">{selected.manufacturer_org || selected.manufacturer_name || "—"}</span></div>
                  </div>
                </section>

                {/* COMPOSITION */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <FlaskConical className="w-3.5 h-3.5" /> Composition / Active Ingredients
                  </h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900 text-slate-200">
                    {selected.composition || selected.description || "No composition provided."}
                  </div>
                </section>

                {/* STORAGE REQUIREMENTS */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Thermometer className="w-3.5 h-3.5" /> Storage Requirements
                  </h5>
                  <div className="grid grid-cols-2 gap-3 bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <div>
                      <span className="text-slate-500 block text-[10px] flex items-center gap-1"><Thermometer className="w-3 h-3" /> Temperature</span>
                      <span className="text-emerald-400 font-bold text-sm font-mono">{selected.min_temp}°C – {selected.max_temp}°C</span>
                    </div>
                    <div>
                      <span className="text-slate-500 block text-[10px] flex items-center gap-1"><Droplets className="w-3 h-3" /> Humidity</span>
                      <span className="text-blue-400 font-bold text-sm font-mono">{selected.min_humidity}% – {selected.max_humidity}%</span>
                    </div>
                  </div>
                </section>

                {/* MEDICINE IMAGE */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Image className="w-3.5 h-3.5" /> Medicine Image
                  </h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    {selected.image_data ? (
                      <img src={selected.image_data} alt={selected.name} className="max-w-full max-h-64 rounded-lg border border-slate-800 object-contain" />
                    ) : (
                      <p className="text-slate-500 text-[10px] font-mono">No medicine image uploaded.</p>
                    )}
                  </div>
                </section>

                {/* REGULATORY / LICENSE INFORMATION */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <BadgeCheck className="w-3.5 h-3.5" /> Regulatory / License Information
                  </h5>
                  <div className="grid grid-cols-1 gap-3 bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <div><span className="text-slate-500 block text-[10px]">License Number</span><span className="text-slate-200 font-mono">{selected.license_number || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Description</span><span className="text-slate-200">{selected.description || "—"}</span></div>
                  </div>
                </section>

                {/* COMPLIANCE DOCUMENT */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5" /> Compliance Document
                  </h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <p className="text-slate-400 text-[10px] font-mono mb-2">
                      Packaging & license evidence (admin-only access).
                    </p>
                    {!showDocs ? (
                      <button
                        onClick={handleViewDocs}
                        disabled={docLoading}
                        className="px-3 py-1.5 bg-blue-900/40 border border-blue-500/30 text-blue-300 rounded-lg text-[10px] font-mono font-bold flex items-center gap-1.5 hover:bg-blue-800/40 disabled:opacity-50"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        {docLoading ? "Loading..." : "View Compliance Documents"}
                      </button>
                    ) : docData && (
                      <div className="space-y-4">
                        {docData.packaging_image && (
                          <div>
                            <p className="text-[10px] font-mono text-slate-500 mb-1">Packaging Image</p>
                            {isImage(docData.packaging_image) ? (
                              <img src={docData.packaging_image} alt="Packaging" className="max-w-full max-h-64 rounded-lg border border-slate-800" />
                            ) : isPdf(docData.packaging_image) ? (
                              <iframe src={docData.packaging_image} title="Packaging PDF" className="w-full h-64 rounded-lg border border-slate-800 bg-white" />
                            ) : (
                              <a href={docData.packaging_image} target="_blank" rel="noopener noreferrer" className="text-blue-400 underline text-[10px] font-mono">Open packaging document</a>
                            )}
                          </div>
                        )}
                        {docData.license_image && (
                          <div>
                            <p className="text-[10px] font-mono text-slate-500 mb-1">License Document</p>
                            {isImage(docData.license_image) ? (
                              <img src={docData.license_image} alt="License" className="max-w-full max-h-64 rounded-lg border border-slate-800" />
                            ) : isPdf(docData.license_image) ? (
                              <iframe src={docData.license_image} title="License PDF" className="w-full h-64 rounded-lg border border-slate-800 bg-white" />
                            ) : (
                              <a href={docData.license_image} target="_blank" rel="noopener noreferrer" className="text-blue-400 underline text-[10px] font-mono">Open license document</a>
                            )}
                          </div>
                        )}
                        {!docData.packaging_image && !docData.license_image && (
                          <p className="text-slate-500 text-[10px] font-mono">No compliance documents uploaded.</p>
                        )}
                      </div>
                    )}
                  </div>
                </section>

                {/* Status */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider mb-2">Status</h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900 space-y-2">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 text-[10px] font-bold rounded border font-mono ${statusBadgeClass(selected.approval_status)}`}>
                        {selected.approval_status.toUpperCase()}
                      </span>
                      <span className="text-slate-500 text-[10px]">Submitted {formatDate(selected.submitted_at || selected.created_at)}</span>
                    </div>
                    {selected.approved_by && (
                      <p className="text-slate-400 text-[10px] font-mono">Approved/acted by: {selected.approved_by}</p>
                    )}
                    {selected.approved_at && (
                      <p className="text-slate-400 text-[10px] font-mono">Action at: {formatDate(selected.approved_at)}</p>
                    )}
                    {selected.rejection_reason && (
                      <p className="text-rose-400 text-[10px] font-mono">Reason: {selected.rejection_reason}</p>
                    )}
                  </div>
                </section>

                {/* Actions */}
                <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-900">
                  {selected.approval_status === "Pending" && (
                    <>
                      <button
                        onClick={handleApprove}
                        disabled={actionLoading}
                        className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white rounded-xl text-xs font-bold font-mono flex items-center gap-1.5"
                      >
                        <CheckCircle className="w-3.5 h-3.5" /> Approve
                      </button>
                      <button
                        onClick={() => { setShowRejectDialog(true); }}
                        disabled={actionLoading}
                        className="px-4 py-2 bg-rose-900/50 hover:bg-rose-800/50 disabled:opacity-50 text-rose-300 border border-rose-500/30 rounded-xl text-xs font-bold font-mono flex items-center gap-1.5"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </button>
                    </>
                  )}
                  {selected.approval_status !== "Pending" && (
                    <span className="text-[10px] font-mono text-slate-500 flex items-center gap-1.5">
                      <Lock className="w-3.5 h-3.5" /> This submission has already been {selected.approval_status.toLowerCase()}.
                    </span>
                  )}
                </div>

                {/* Reject dialog */}
                {showRejectDialog && (
                  <div className="bg-rose-950/20 border border-rose-500/20 rounded-xl p-4 space-y-3">
                    <p className="text-rose-300 text-xs font-bold">Rejection Reason (required)</p>
                    <textarea
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                      rows={3}
                      placeholder="Enter reason for rejection..."
                      className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-200 focus:border-rose-500/50 outline-none resize-none"
                    />
                    <div className="flex gap-2">
                      <button
                        onClick={handleReject}
                        disabled={actionLoading || !rejectReason.trim()}
                        className="px-4 py-1.5 bg-rose-600 hover:bg-rose-500 disabled:opacity-50 text-white rounded-lg text-xs font-bold"
                      >
                        Confirm Reject
                      </button>
                      <button
                        onClick={() => { setShowRejectDialog(false); setRejectReason(""); }}
                        className="px-4 py-1.5 bg-slate-800 text-slate-300 rounded-lg text-xs"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
