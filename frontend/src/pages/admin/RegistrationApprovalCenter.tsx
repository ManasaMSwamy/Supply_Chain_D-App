import React, { useState, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Users,
  Building2,
  Hospital,
  Truck,
  Pill,
  XCircle,
  PauseCircle,
  RefreshCw,
  CheckCircle,
  FileText,
  Eye,
  X,
  AlertTriangle,
  Clock,
  MapPin,
  Mail,
  Phone,
  Shield,
  Filter,
} from "lucide-react";
import type {
  AdminRegistration,
  AdminRegistrationSummary,
} from "../../../../src/types";

type StatusFilter = "All" | "Pending" | "Approved" | "Rejected" | "Suspended";

interface RegistrationApprovalCenterProps {
  token: string;
  fetchAdminRegistrationSummary: () => Promise<AdminRegistrationSummary | null>;
  fetchAdminRegistrations: (status?: string) => Promise<AdminRegistration[]>;
  fetchAdminRegistrationDetail: (id: string) => Promise<AdminRegistration | null>;
  fetchAdminRegistrationDocument: (id: string) => Promise<string | null>;
  approveAdminRegistration: (id: string) => Promise<{ ok: boolean; data?: AdminRegistration; error?: string }>;
  rejectAdminRegistration: (id: string, reason: string) => Promise<{ ok: boolean; data?: AdminRegistration; error?: string }>;
  suspendAdminRegistration: (id: string, reason?: string) => Promise<{ ok: boolean; data?: AdminRegistration; error?: string }>;
}

const STATUS_FILTERS: StatusFilter[] = ["All", "Pending", "Approved", "Rejected", "Suspended"];

function statusBadgeClass(status: string): string {
  switch (status) {
    case "Pending":
      return "bg-amber-500/10 text-amber-400 border-amber-500/20";
    case "Approved":
      return "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
    case "Rejected":
      return "bg-rose-500/10 text-rose-400 border-rose-500/20";
    case "Suspended":
      return "bg-orange-500/10 text-orange-400 border-orange-500/20";
    default:
      return "bg-slate-500/10 text-slate-400 border-slate-500/20";
  }
}

function formatLocation(r: AdminRegistration): string {
  const parts = [r.city, r.state, r.country].filter(Boolean);
  return parts.length ? parts.join(", ") : "—";
}

function formatDate(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function RegistrationApprovalCenter({
  token,
  fetchAdminRegistrationSummary,
  fetchAdminRegistrations,
  fetchAdminRegistrationDetail,
  fetchAdminRegistrationDocument,
  approveAdminRegistration,
  rejectAdminRegistration,
  suspendAdminRegistration,
}: RegistrationApprovalCenterProps) {
  const [summary, setSummary] = useState<AdminRegistrationSummary | null>(null);
  const [registrations, setRegistrations] = useState<AdminRegistration[]>([]);
  const [filter, setFilter] = useState<StatusFilter>("All");
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [selected, setSelected] = useState<AdminRegistration | null>(null);
  const [showRejectDialog, setShowRejectDialog] = useState(false);
const [showSuspendDialog, setShowSuspendDialog] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [suspendReason, setSuspendReason] = useState("");
  const [documentData, setDocumentData] = useState<string | null>(null);
  const [documentLoading, setDocumentLoading] = useState(false);
  const [showDocument, setShowDocument] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setLoadError(null);
    try {
      const [sum, regs] = await Promise.all([
        fetchAdminRegistrationSummary(),
        fetchAdminRegistrations(filter === "All" ? undefined : filter),
      ]);
      setSummary(sum);
      setRegistrations(regs);
    } catch (e) {
      console.error("Failed to load registrations:", e);
      setLoadError(e instanceof Error ? e.message : "Failed to load registrations from the backend.");
    } finally {
      setLoading(false);
    }
  }, [token, filter, fetchAdminRegistrationSummary, fetchAdminRegistrations]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openDetail = async (reg: AdminRegistration) => {
    const detail = await fetchAdminRegistrationDetail(reg.id);
    setSelected(detail ?? reg);
    setDocumentData(null);
    setShowDocument(false);
  };

  const closeDetail = () => {
    setSelected(null);
    setShowRejectDialog(false);
    setShowSuspendDialog(false);
    setRejectReason("");
    setSuspendReason("");
    setDocumentData(null);
    setShowDocument(false);
  };

  const refreshAfterAction = async (updated?: AdminRegistration | null) => {
    await loadData();
    if (updated) {
      setSelected(updated);
    } else if (selected) {
      const detail = await fetchAdminRegistrationDetail(selected.id);
      if (detail) setSelected(detail);
    }
  };

  const handleApprove = async () => {
    if (!selected) return;
    const org = selected.organization_name || selected.username;
    const confirmed = window.confirm(
      `Approve this ${selected.role} registration for ${org}?`
    );
    if (!confirmed) return;

    setActionLoading(true);
    setFeedback(null);
    const result = await approveAdminRegistration(selected.id);
    setActionLoading(false);

    if (result.ok && result.data) {
      setFeedback({ type: "success", message: `Registration approved for ${org}.` });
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
    const result = await rejectAdminRegistration(selected.id, rejectReason.trim());
    setActionLoading(false);

    if (result.ok && result.data) {
      setFeedback({ type: "success", message: "Registration rejected." });
      setShowRejectDialog(false);
      setRejectReason("");
      await refreshAfterAction(result.data);
    } else {
      setFeedback({ type: "error", message: result.error || "Rejection failed." });
    }
  };

  const handleSuspend = async () => {
    if (!selected) return;
    const org = selected.organization_name || selected.username;
    const confirmed = window.confirm(`Suspend approved account for ${org}?`);
    if (!confirmed) return;

    setActionLoading(true);
    setFeedback(null);
    const result = await suspendAdminRegistration(selected.id, suspendReason.trim() || undefined);
    setActionLoading(false);

    if (result.ok && result.data) {
      setFeedback({ type: "success", message: "Account suspended." });
      setShowSuspendDialog(false);
      setSuspendReason("");
      await refreshAfterAction(result.data);
    } else {
      setFeedback({ type: "error", message: result.error || "Suspension failed." });
    }
  };

  const handleViewDocument = async () => {
    if (!selected?.has_compliance_doc) return;
    setDocumentLoading(true);
    const data = await fetchAdminRegistrationDocument(selected.id);
    setDocumentLoading(false);
    if (data) {
      setDocumentData(data);
      setShowDocument(true);
    } else {
      setFeedback({ type: "error", message: "Could not load compliance document." });
    }
  };

  const isImageDoc = documentData?.startsWith("data:image/");
  const isPdfDoc = documentData?.startsWith("data:application/pdf");

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-4 border-b border-slate-900">
        <div>
          <h3 className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
            <Shield className="w-5 h-5 text-indigo-400" />
            Admin Registration Approval Center
          </h3>
          <p className="text-slate-400 text-xs mt-0.5">
            Review and manage Manufacturer, Distributor, Pharmacy &amp; Hospital organization registrations.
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

      {/* Future medicine review placeholder */}
      <div className="hidden" aria-hidden="true" data-future-section="medicine-regulatory-review" />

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
      <div className="grid grid-cols-2 lg:grid-cols-7 gap-3">
        {[
          { label: "Pending", value: summary?.pending ?? 0, icon: Clock, color: "text-amber-400" },
          { label: "Approved Mfr", value: summary?.approved_manufacturers ?? 0, icon: Building2, color: "text-emerald-400" },
          { label: "Approved Dist", value: summary?.approved_distributors ?? 0, icon: Truck, color: "text-teal-400" },
          { label: "Approved Phar", value: summary?.approved_pharmacies ?? 0, icon: Pill, color: "text-purple-400" },
          { label: "Approved Hosp", value: summary?.approved_hospitals ?? 0, icon: Hospital, color: "text-blue-400" },
          { label: "Rejected", value: summary?.rejected ?? 0, icon: XCircle, color: "text-rose-400" },
          { label: "Suspended", value: summary?.suspended ?? 0, icon: PauseCircle, color: "text-orange-400" },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="bg-[#0b1424] border border-blue-950/55 p-4 rounded-2xl">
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
                ? "bg-indigo-950/50 text-indigo-300 border-indigo-500/40"
                : "bg-slate-950/60 text-slate-400 border-slate-800 hover:border-slate-700"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

{/* Registration table */}
      <div className="bg-[#080d1a] border border-slate-900 rounded-2xl overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 font-mono text-xs">Loading registrations...</div>
        ) : loadError ? (
          <div className="p-12 text-center">
            <AlertTriangle className="w-8 h-8 text-rose-400 mx-auto mb-3" />
            <p className="text-rose-400 font-mono text-xs font-bold uppercase tracking-wider mb-1">Failed to load registrations</p>
            <p className="text-slate-500 font-mono text-xs">{loadError}</p>
            <button
              onClick={loadData}
              className="mt-4 px-4 py-2 bg-indigo-900/40 border border-indigo-500/30 text-indigo-300 rounded-lg text-[10px] font-mono font-bold hover:bg-indigo-800/40"
            >
              Retry
            </button>
          </div>
        ) : registrations.length === 0 ? (
          <div className="p-12 text-center text-slate-500 font-mono text-xs">
            No registrations found for filter: {filter}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-900 bg-slate-950/60 text-slate-500 font-mono">
                  <th className="p-4">ORGANIZATION</th>
                  <th className="p-4">ROLE</th>
                  <th className="p-4">USERNAME</th>
                  <th className="p-4">EMAIL</th>
                  <th className="p-4">LICENSE</th>
                  <th className="p-4">LOCATION</th>
                  <th className="p-4">STATUS</th>
                  <th className="p-4">DOC</th>
                  <th className="p-4">REGISTERED</th>
                  <th className="p-4 text-center">ACTION</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-900/50">
                {registrations.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-900/30 transition-colors">
                    <td className="p-4 font-bold text-slate-200">{r.organization_name || "—"}</td>
                    <td className="p-4">
                      <span className="px-2 py-0.5 bg-slate-800 text-slate-300 font-mono text-[10px] rounded border border-slate-700">
                        {r.role}
                      </span>
                    </td>
                    <td className="p-4 font-mono text-slate-300">{r.username}</td>
                    <td className="p-4 font-mono text-slate-400">{r.email}</td>
                    <td className="p-4 font-mono text-slate-400">{r.license_number || "—"}</td>
                    <td className="p-4 text-slate-400">{formatLocation(r)}</td>
                    <td className="p-4">
                      <span className={`px-2 py-0.5 text-[10px] font-bold rounded border font-mono ${statusBadgeClass(r.approval_status)}`}>
                        {r.approval_status.toUpperCase()}
                      </span>
                    </td>
                    <td className="p-4">
                      {r.has_compliance_doc ? (
                        <span className="text-emerald-400 text-[10px] font-mono">Available</span>
                      ) : (
                        <span className="text-slate-600 text-[10px] font-mono">None</span>
                      )}
                    </td>
                    <td className="p-4 text-slate-500 font-mono text-[10px]">{formatDate(r.created_at)}</td>
                    <td className="p-4 text-center">
                      <button
                        onClick={() => openDetail(r)}
                        className="px-3 py-1 bg-indigo-900/40 border border-indigo-500/30 text-indigo-300 rounded-lg text-[10px] font-mono font-bold hover:bg-indigo-800/40"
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
              className="bg-[#080d19] border-2 border-slate-800 rounded-3xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-2xl"
            >
              <div className="sticky top-0 bg-[#080d19] border-b border-slate-900 p-5 flex justify-between items-center z-10">
                <div>
                  <h4 className="text-sm font-bold text-white font-mono uppercase tracking-wider">
                    Registration Review
                  </h4>
                  <p className="text-[10px] text-slate-500 font-mono mt-0.5">ID: {selected.id}</p>
                </div>
                <button onClick={closeDetail} className="p-1.5 text-slate-400 hover:text-white rounded-lg">
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="p-5 space-y-5 text-xs">
                {/* Organization */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-indigo-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Building2 className="w-3.5 h-3.5" /> Organization
                  </h5>
                  <div className="grid grid-cols-2 gap-3 bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <div><span className="text-slate-500 block text-[10px]">Name</span><span className="text-slate-200">{selected.organization_name || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Role</span><span className="text-slate-200">{selected.role}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">License</span><span className="text-slate-200 font-mono">{selected.license_number || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Regulatory #</span><span className="text-slate-200 font-mono">{selected.regulatory_number || "—"}</span></div>
                  </div>
                </section>

                {/* Account */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-indigo-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Users className="w-3.5 h-3.5" /> Account
                  </h5>
                  <div className="grid grid-cols-2 gap-3 bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <div><span className="text-slate-500 block text-[10px]">Username</span><span className="text-slate-200 font-mono">{selected.username}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Email</span><span className="text-slate-200 font-mono flex items-center gap-1"><Mail className="w-3 h-3" />{selected.email}</span></div>
                  </div>
                </section>

                {/* Contact */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-indigo-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Phone className="w-3.5 h-3.5" /> Authorized Contact
                  </h5>
                  <div className="grid grid-cols-2 gap-3 bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    <div><span className="text-slate-500 block text-[10px]">Contact Person</span><span className="text-slate-200">{selected.contact_person || "—"}</span></div>
                    <div><span className="text-slate-500 block text-[10px]">Phone</span><span className="text-slate-200 font-mono">{selected.phone || "—"}</span></div>
                  </div>
                </section>

                {/* Address */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-indigo-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <MapPin className="w-3.5 h-3.5" /> Address
                  </h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900 text-slate-200">
                    <p>{selected.address || "—"}</p>
                    <p className="text-slate-400 mt-1 font-mono text-[10px]">
                      {[selected.city, selected.state, selected.postal_code, selected.country].filter(Boolean).join(", ") || "—"}
                    </p>
                  </div>
                </section>

                {/* Status */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-indigo-400 uppercase tracking-wider mb-2">Status</h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900 space-y-2">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 text-[10px] font-bold rounded border font-mono ${statusBadgeClass(selected.approval_status)}`}>
                        {selected.approval_status.toUpperCase()}
                      </span>
                      <span className="text-slate-500 text-[10px]">Registered {formatDate(selected.created_at)}</span>
                    </div>
                    {selected.approved_by && (
                      <p className="text-slate-400 text-[10px] font-mono">Approved by: {selected.approved_by}</p>
                    )}
                    {selected.approved_at && (
                      <p className="text-slate-400 text-[10px] font-mono">Action at: {formatDate(selected.approved_at)}</p>
                    )}
                    {selected.rejection_reason && (
                      <p className="text-rose-400 text-[10px] font-mono">Reason: {selected.rejection_reason}</p>
                    )}
                  </div>
                </section>

                {/* Compliance document */}
                <section>
                  <h5 className="text-[10px] font-mono font-bold text-indigo-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5" /> Compliance Document
                  </h5>
                  <div className="bg-slate-950/50 p-3 rounded-xl border border-slate-900">
                    {selected.has_compliance_doc ? (
                      <div className="space-y-3">
                        <p className="text-emerald-400 text-[10px] font-mono">Document uploaded</p>
                        {!showDocument ? (
                          <button
                            onClick={handleViewDocument}
                            disabled={documentLoading}
                            className="px-3 py-1.5 bg-blue-900/40 border border-blue-500/30 text-blue-300 rounded-lg text-[10px] font-mono font-bold flex items-center gap-1.5 hover:bg-blue-800/40 disabled:opacity-50"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            {documentLoading ? "Loading..." : "View Document"}
                          </button>
                        ) : documentData && (
                          <div className="space-y-2">
                            {isImageDoc && (
                              <img src={documentData} alt="Compliance document" className="max-w-full max-h-64 rounded-lg border border-slate-800" />
                            )}
                            {isPdfDoc && (
                              <iframe src={documentData} title="Compliance PDF" className="w-full h-64 rounded-lg border border-slate-800 bg-white" />
                            )}
                            {!isImageDoc && !isPdfDoc && (
                              <a href={documentData} target="_blank" rel="noopener noreferrer" className="text-blue-400 underline text-[10px] font-mono">
                                Open document in new tab
                              </a>
                            )}
                          </div>
                        )}
                      </div>
                    ) : (
                      <p className="text-slate-500 text-[10px] font-mono">No compliance document uploaded</p>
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
                        onClick={() => { setShowRejectDialog(true); setShowSuspendDialog(false); }}
                        disabled={actionLoading}
                        className="px-4 py-2 bg-rose-900/50 hover:bg-rose-800/50 disabled:opacity-50 text-rose-300 border border-rose-500/30 rounded-xl text-xs font-bold font-mono flex items-center gap-1.5"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </button>
                    </>
                  )}
                  {selected.approval_status === "Approved" && (
                    <button
                      onClick={() => { setShowSuspendDialog(true); setShowRejectDialog(false); }}
                      disabled={actionLoading}
                      className="px-4 py-2 bg-orange-900/50 hover:bg-orange-800/50 disabled:opacity-50 text-orange-300 border border-orange-500/30 rounded-xl text-xs font-bold font-mono flex items-center gap-1.5"
                    >
                      <PauseCircle className="w-3.5 h-3.5" /> Suspend
                    </button>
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

                {/* Suspend dialog */}
                {showSuspendDialog && (
                  <div className="bg-orange-950/20 border border-orange-500/20 rounded-xl p-4 space-y-3">
                    <p className="text-orange-300 text-xs font-bold">Suspension Reason (optional)</p>
                    <textarea
                      value={suspendReason}
                      onChange={(e) => setSuspendReason(e.target.value)}
                      rows={2}
                      placeholder="Optional reason for suspension..."
                      className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-200 focus:border-orange-500/50 outline-none resize-none"
                    />
                    <div className="flex gap-2">
                      <button
                        onClick={handleSuspend}
                        disabled={actionLoading}
                        className="px-4 py-1.5 bg-orange-600 hover:bg-orange-500 disabled:opacity-50 text-white rounded-lg text-xs font-bold"
                      >
                        Confirm Suspend
                      </button>
                      <button
                        onClick={() => { setShowSuspendDialog(false); setSuspendReason(""); }}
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
