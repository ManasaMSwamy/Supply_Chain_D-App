import React, { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Send,
  Upload,
  Paperclip,
  Bot,
  User,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Pill,
  ShieldCheck,
  FileSearch,
  Sparkles,
  X,
  Info,
  Stethoscope
} from "lucide-react";
import type {
  ChatbotMessage,
  ChatbotHistoryTurn,
  PrescriptionAnalysis,
  AnalyzedMedicine,
  MedicineDbMatch
} from "../../../src/types";

const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_SIZE_MB = 8;

interface MedicineAssistantProps {
  token: string;
  role: string;
}

export default function MedicineAssistant({ token, role }: MedicineAssistantProps) {
  const [messages, setMessages] = useState<ChatbotMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<{ configured: boolean } | null>(null);
  const [analysis, setAnalysis] = useState<PrescriptionAnalysis | null>(null);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [followUp, setFollowUp] = useState("");
  const [followUpLoading, setFollowUpLoading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const [history, setHistory] = useState<ChatbotHistoryTurn[]>([]);

  // Check Groq configuration status on mount
  useEffect(() => {
    const checkStatus = async () => {
      try {
        const headers: Record<string, string> = {};
        if (token) {
          headers.Authorization = `Bearer ${token}`;
        }
        const res = await fetch("/api/chatbot/status", { headers });
        if (res.ok) {
          const data = await res.json();
          setStatus(data);
        }
      } catch {
        // ignore
      }
    };
    checkStatus();
  }, [token]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, analysis, loading, followUpLoading]);

  const pushMessage = (roleChat: "user" | "assistant", content: string) => {
    setMessages((prev) => [...prev, { role: roleChat, content }]);
    setHistory((prev) => [...prev, { role: roleChat, content }]);
  };

  const handleSend = async () => {
    const msg = input.trim();
    if (!msg) {
      setError("Please enter a question or description before sending.");
      return;
    }
    setError(null);
    setInput("");
    pushMessage("user", msg);
    setLoading(true);
    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json"
      };
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const res = await fetch("/api/chatbot/chat", {
        method: "POST",
        headers,
        body: JSON.stringify({ message: msg, history })
      });
      const data = await res.json();
      if (res.ok) {
        pushMessage("assistant", data.answer || "No response received.");
      } else {
        pushMessage("assistant", data.detail || "The AI service could not be reached. Please try again.");
      }
    } catch {
      pushMessage("assistant", "Network error. Please check your connection and try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleFileSelect = (file: File | undefined | null) => {
    if (!file) return;
    if (!ALLOWED_TYPES.includes(file.type)) {
      setError("Unsupported file type. Please upload a medicine photo as JPG, JPEG, PNG, or WEBP.");
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setError(`The file is too large. Please upload a medicine photo smaller than ${MAX_SIZE_MB} MB.`);
      return;
    }
    setError(null);
    setSelectedFile(file);
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      setError("Please select a medicine photo to upload.");
      return;
    }
    setError(null);
    setUploading(true);
    setAnalysis(null);
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      const headers: Record<string, string> = {};
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const res = await fetch("/api/chatbot/prescription", {
        method: "POST",
        headers,
        body: formData
      });
      const data = await res.json();
      if (res.ok) {
        setAnalysis(data as PrescriptionAnalysis);
        const medNames = (data.medicines || [])
          .map((m: AnalyzedMedicine) => m.name)
          .filter(Boolean)
          .join(", ");
        pushMessage(
          "user",
          `[Uploaded medicine photo: ${selectedFile.name}] Please explain the medicine product.`
        );
        if (medNames) {
          // Store context for follow-up questions
          setHistory((prev) => [
            ...prev,
            {
              role: "assistant",
              content: `Medicine photo analyzed. Medicines identified: ${medNames}.`
            }
          ]);
        }
        // On success the file is no longer needed.
        setSelectedFile(null);
      } else {
        // Keep the selected file so the user can retry. The error detail is
        // already sanitized by the backend (no secrets or raw stack traces).
        setError(data.detail || "Failed to analyze the medicine photo. Please try again.");
      }
    } catch {
      setError("Network error while uploading the medicine photo. Please try again.");
    } finally {
      setUploading(false);
    }
  };

  const handleFollowUp = async () => {
    const q = followUp.trim();
    if (!q) {
      setError("Please enter a follow-up question.");
      return;
    }
    setError(null);
    setFollowUp("");
    pushMessage("user", q);
    setFollowUpLoading(true);
    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json"
      };
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const res = await fetch("/api/chatbot/chat", {
        method: "POST",
        headers,
        body: JSON.stringify({ message: q, history })
      });
      const data = await res.json();
      if (res.ok) {
        pushMessage("assistant", data.answer || "No response received.");
      } else {
        pushMessage("assistant", data.detail || "The AI service could not be reached. Please try again.");
      }
    } catch {
      pushMessage("assistant", "Network error. Please check your connection and try again.");
    } finally {
      setFollowUpLoading(false);
    }
  };

  const renderDbBadge = (db: MedicineDbMatch | null | undefined) => {
    if (!db) return null;
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-bold font-mono bg-teal-500/10 text-teal-400 border border-teal-500/20">
        <CheckCircle2 className="w-3 h-3" /> Registry Match: {db.name}
      </span>
    );
  };

  const renderList = (items: unknown) => {
    if (!items) return null;
    const list = Array.isArray(items) ? items : [items];
    if (list.length === 0) return null;
    return (
      <ul className="space-y-1 text-xs text-slate-300">
        {list.map((item, index) => {
          const value = typeof item === "string" ? item : item && typeof item === "object" && "name" in item ? String((item as { name?: string }).name || "") : String(item || "");
          return <li key={index} className="flex gap-2"><span className="text-teal-400">•</span><span>{value}</span></li>;
        })}
      </ul>
    );
  };

  const renderEvidenceBlock = (med: AnalyzedMedicine) => {
    const evidence = med.evidence || {};
    const readable = Array.isArray(evidence.readable_information) ? evidence.readable_information : [];
    const unclear = Array.isArray(evidence.unclear_information) ? evidence.unclear_information : [];
    const notFound = Array.isArray(evidence.not_found) ? evidence.not_found : [];
    if (readable.length === 0 && unclear.length === 0 && notFound.length === 0) {
      return null;
    }
    return (
      <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
        <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
          <Info className="w-3.5 h-3.5 text-teal-400" /> IMAGE EVIDENCE
        </div>
        <div className="mt-3 space-y-2 text-xs text-slate-300">
          {readable.length > 0 && (
            <div>
              <p className="text-[10px] uppercase text-emerald-400 font-mono mb-1">Clearly readable</p>
              <ul className="space-y-1">
                {readable.map((item, index) => <li key={index} className="flex gap-2"><span className="text-teal-400">•</span><span>{item}</span></li>)}
              </ul>
            </div>
          )}
          {unclear.length > 0 && (
            <div>
              <p className="text-[10px] uppercase text-amber-400 font-mono mb-1">Unclear / not confidently readable</p>
              <ul className="space-y-1">
                {unclear.map((item, index) => <li key={index} className="flex gap-2"><span className="text-amber-400">•</span><span>{item}</span></li>)}
              </ul>
            </div>
          )}
          {notFound.length > 0 && (
            <div>
              <p className="text-[10px] uppercase text-slate-500 font-mono mb-1">Not found in the image</p>
              <ul className="space-y-1">
                {notFound.map((item, index) => <li key={index} className="flex gap-2"><span className="text-slate-500">•</span><span>{item}</span></li>)}
              </ul>
            </div>
          )}
        </div>
      </div>
    );
  };

  const renderMedicineCard = (med: AnalyzedMedicine, idx: number) => {
    const db = med.db_match;
    const ingredients = Array.isArray(med.ingredients) ? med.ingredients : [];
    const precautions = Array.isArray(med.precautions) ? med.precautions : med.precautions ? [med.precautions] : [];
    const sideEffects = Array.isArray(med.side_effects) ? med.side_effects : med.side_effects ? [med.side_effects] : [];
    const interactions = Array.isArray(med.interactions) ? med.interactions : med.interactions ? [med.interactions] : [];
    const verification = med.supplychain_dapp_verification || {};
    const confidence = (med.confidence || "medium").toLowerCase();
    const confidenceClass = confidence === "high"
      ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
      : confidence === "low"
        ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
        : "bg-sky-500/10 text-sky-400 border-sky-500/20";

    return (
      <motion.div
        key={idx}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="bg-[#0d1117] border border-teal-800/40 rounded-2xl p-4 space-y-4"
      >
        <div className="flex items-start justify-between gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            <div className="p-1.5 bg-teal-500/10 rounded-lg border border-teal-500/20">
              <Pill className="w-4 h-4 text-teal-400" />
            </div>
            <div>
              <p className="text-[10px] uppercase tracking-wider text-teal-400 font-mono">SUPPLYCHAIN D-APP MEDICINE INTELLIGENCE REPORT</p>
              <p className="text-sm font-bold text-slate-100">{med.name || "Unable to identify the medicine confidently"}</p>
              <p className="text-[10px] text-slate-400 font-mono">Product packaging analysis · evidence-based summary</p>
            </div>
          </div>
          <div className={`px-2.5 py-1 rounded-full text-[10px] font-bold uppercase border ${confidenceClass}`}>
            {confidence}
          </div>
        </div>

        <div className="grid gap-3 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
              <FileSearch className="w-3.5 h-3.5 text-teal-400" /> MEDICINE IDENTIFICATION
            </div>
            <div className="mt-3 grid gap-2 text-xs">
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Brand / Product Name</span><span className="text-slate-100 text-right">{med.name || "Not clearly visible"}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Generic / Active Ingredient</span><span className="text-slate-100 text-right">{med.generic_name || "Not clearly visible"}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Strength</span><span className="text-slate-100 text-right">{med.strength || "Not clearly visible"}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Dosage Form</span><span className="text-slate-100 text-right">{med.dosage_form || "Not clearly visible"}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Dosage instructions</span><span className="text-slate-100 text-right">{med.dosage || "Not clearly visible in the uploaded image."}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Manufacturer</span><span className="text-slate-100 text-right">{med.manufacturer || "Not clearly visible"}</span></div>
              <div className="flex justify-between gap-3"><span className="text-slate-500">Pack Information</span><span className="text-slate-100 text-right">{med.pack_info || "Not clearly visible"}</span></div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
              <Sparkles className="w-3.5 h-3.5 text-teal-400" /> WHAT IS IT USED FOR?
            </div>
            <p className="mt-3 text-sm text-slate-200 leading-relaxed">{med.purpose || "Not clearly visible in the uploaded image."}</p>
          </div>
        </div>

        {renderEvidenceBlock(med)}

        {ingredients.length > 0 && (
          <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
              <ShieldCheck className="w-3.5 h-3.5 text-teal-400" /> COMPOSITION INTELLIGENCE
            </div>
            <div className="mt-3 space-y-2">
              {ingredients.map((ingredient, ingredientIdx) => (
                <div key={ingredientIdx} className="rounded-lg border border-slate-800/60 bg-[#0d1117] p-2.5">
                  <p className="text-sm font-semibold text-slate-100">{ingredient.name || "Ingredient not clearly visible"}</p>
                  <p className="text-[11px] text-slate-400">{ingredient.strength || "Strength not clearly visible"}</p>
                  <p className="text-[11px] text-slate-300 mt-1">{ingredient.description || "General role not clearly visible."}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="grid gap-3 lg:grid-cols-2">
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-amber-300 font-mono">
              <AlertTriangle className="w-3.5 h-3.5" /> SAFETY INTELLIGENCE
            </div>
            <div className="mt-3 space-y-3 text-xs text-slate-200">
              <div>
                <p className="text-[10px] uppercase text-amber-400 font-mono mb-1">Precautions</p>
                {renderList(precautions) || <p className="text-slate-400">Not clearly visible in the uploaded image.</p>}
              </div>
              <div>
                <p className="text-[10px] uppercase text-amber-400 font-mono mb-1">Common side effects</p>
                {renderList(sideEffects) || <p className="text-slate-400">Not clearly visible in the uploaded image.</p>}
              </div>
              <div>
                <p className="text-[10px] uppercase text-amber-400 font-mono mb-1">Interactions</p>
                {renderList(interactions) || <p className="text-slate-400">Not clearly visible in the uploaded image.</p>}
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
              <Info className="w-3.5 h-3.5 text-teal-400" /> USAGE INFORMATION
            </div>
            <div className="mt-3 grid gap-2 text-xs">
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Route</span><span className="text-slate-100 text-right">{med.route || "Not clearly visible"}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Dosage instructions</span><span className="text-slate-100 text-right">{med.dosage || "Not clearly visible in the uploaded image."}</span></div>
              <div className="flex justify-between gap-3 border-b border-slate-800/70 pb-1.5"><span className="text-slate-500">Duration</span><span className="text-slate-100 text-right">{med.duration || "Not clearly visible in the uploaded image."}</span></div>
              <div className="flex justify-between gap-3"><span className="text-slate-500">Prescription / OTC</span><span className="text-slate-100 text-right">{med.prescription_status || "Not clearly visible"}</span></div>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-teal-800/40 bg-[#0a0f1d] p-3">
          <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
            <CheckCircle2 className="w-3.5 h-3.5 text-teal-400" /> SUPPLYCHAIN D-APP VERIFICATION
          </div>
          <div className="mt-3 grid gap-2 text-xs md:grid-cols-3">
            <div className="rounded-lg border border-slate-800/70 bg-slate-950/40 p-2"><p className="text-[10px] uppercase text-slate-500">Medicine database match</p><p className="mt-1 font-semibold text-slate-100">{db ? "✅ Matched" : "⚠️ No reliable match"}</p></div>
            <div className="rounded-lg border border-slate-800/70 bg-slate-950/40 p-2"><p className="text-[10px] uppercase text-slate-500">Manufacturer match</p><p className="mt-1 font-semibold text-slate-100">{verification.manufacturer_match ? "✅ Matched" : verification.manufacturer_match === false ? "⚠️ Different / unclear" : "— Not available"}</p></div>
            <div className="rounded-lg border border-slate-800/70 bg-slate-950/40 p-2"><p className="text-[10px] uppercase text-slate-500">Composition match</p><p className="mt-1 font-semibold text-slate-100">{verification.composition_match ? "✅ Matched" : verification.composition_match === false ? "⚠️ Could not verify" : "— Not available"}</p></div>
          </div>
          <div className="mt-3 rounded-lg border border-slate-800/70 bg-slate-950/40 p-2.5">
            <p className="text-[10px] uppercase text-slate-500">Verification status</p>
            <p className="mt-1 text-sm font-semibold text-slate-100">
              {verification.status === "match"
                ? "🟢 VERIFIED AGAINST SUPPLYCHAIN D-APP REGISTRY"
                : verification.status === "not_enough_evidence"
                ? "🟡 REGISTRY RECORD FOUND — INSUFFICIENT IMAGE EVIDENCE"
                : verification.status === "not_registered"
                ? "⚪ NOT REGISTERED IN SUPPLYCHAIN D-APP REGISTRY"
                : "🔴 NOT VERIFIED"}
            </p>
          </div>
        </div>

        <div className="grid gap-3 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
              <Bot className="w-3.5 h-3.5 text-teal-400" /> AI IDENTIFICATION CONFIDENCE
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-100 uppercase">{confidence}</p>
            <p className="mt-1 text-xs text-slate-300">{med.confidence_reason || "Product information was reviewed from the uploaded image."}</p>
          </div>
          <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3">
            <div className="flex items-center gap-2 text-[10px] uppercase text-slate-400 font-mono">
              <Info className="w-3.5 h-3.5 text-teal-400" /> IMAGE QUALITY CHECK
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-100">{med.image_quality || "Image quality was not explicitly assessed."}</p>
            <p className="mt-1 text-xs text-slate-300">{(med.image_quality || "").toLowerCase().includes("blurry") || (med.image_quality || "").toLowerCase().includes("dark") || (med.image_quality || "").toLowerCase().includes("obstruct") ? "Some package text may be unclear. Upload a closer, well-lit image of the front and back of the package for better identification." : "The uploaded image appears suitable for package-based review."}</p>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800/70 bg-slate-950/40 p-3 text-[11px] text-slate-400 leading-relaxed">
          This information is educational and does not replace advice from a doctor or pharmacist. If the product identity is uncertain, confirm it with a pharmacist or doctor before use.
        </div>
      </motion.div>
    );
  };

  const renderAnalysis = () => {
    if (!analysis) return null;
    return (
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="space-y-4"
      >
        <div className="bg-[#0a0f1d] border border-teal-800/40 rounded-2xl p-4 space-y-3">
          <div className="flex items-center gap-2">
            <div className="p-1.5 bg-teal-500/10 rounded-lg border border-teal-500/20">
              <FileSearch className="w-4 h-4 text-teal-400" />
            </div>
            <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider font-mono flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-teal-400" /> Medicine Photo Intelligence
            </h3>
          </div>

          {analysis.urgent_warning && (
            <div className="p-3 bg-rose-950/30 border border-rose-500/30 rounded-xl flex items-start gap-2 text-xs text-rose-300">
              <AlertTriangle className="w-4 h-4 text-rose-400 flex-shrink-0 mt-0.5" />
              <span>
                The symptoms/instructions described may relate to a serious condition. Please seek
                professional medical attention promptly.
              </span>
            </div>
          )}

          {analysis.summary && (
            <div className="text-xs text-slate-300 leading-relaxed">
              <span className="text-slate-500 font-mono text-[9px] uppercase block mb-1">Summary</span>
              {analysis.summary}
            </div>
          )}

          {analysis.medicines && analysis.medicines.length > 0 ? (
            <div className="space-y-3">
              {analysis.medicines.map((m, i) => renderMedicineCard(m, i))}
            </div>
          ) : (
            <div className="p-3 bg-amber-950/20 border border-amber-500/20 rounded-xl text-xs text-amber-300 flex items-start gap-2">
              <Info className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
              <span>
                Unable to clearly read any medicine from the photo. No medicine names were guessed.
              </span>
            </div>
          )}

          {analysis.uncertain_text && analysis.uncertain_text.length > 0 && (
            <div className="p-3 bg-amber-950/10 border border-amber-500/10 rounded-xl text-xs text-amber-200/80">
              <span className="text-amber-400 font-bold font-mono text-[9px] uppercase block mb-1">
                Unable to clearly read this medicine detail from the photo:
              </span>
              <ul className="list-disc list-inside space-y-0.5">
                {analysis.uncertain_text.map((u, i) => <li key={i}>{u}</li>)}
              </ul>
            </div>
          )}

          {analysis.notes && (
            <div className="p-3 bg-slate-900/40 border border-slate-800 rounded-xl text-[11px] text-slate-400 leading-relaxed">
              {analysis.notes}
            </div>
          )}
        </div>

        {/* Follow-up input */}
        <div className="bg-[#0a0f1d] border border-teal-800/40 rounded-2xl p-4">
          <p className="text-xs text-slate-400 mb-3 font-mono">
            Ask a follow-up question about this medicine photo:
          </p>
          <div className="flex gap-2">
            <input
              type="text"
              value={followUp}
              onChange={(e) => setFollowUp(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleFollowUp()}
              placeholder="e.g. What is this medicine used for? Are there side effects?"
              className="flex-1 px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-teal-500 outline-none"
            />
            <button
              onClick={handleFollowUp}
              disabled={followUpLoading}
              className="px-4 py-2 bg-teal-500 hover:bg-teal-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer"
            >
              {followUpLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
              Send
            </button>
          </div>
        </div>
      </motion.div>
    );
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="bg-[#0a0f1d] border border-teal-800/40 rounded-2xl p-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-teal-500/10 rounded-xl border border-teal-500/20">
            <Stethoscope className="w-5 h-5 text-teal-400" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-1.5">
              <Bot className="w-4 h-4 text-teal-400" /> Public Medicine Assistant
            </h3>
            <p className="text-[10px] text-slate-400 font-mono mt-0.5">
              Public medicine information assistant · Powered by Groq AI
            </p>
          </div>
          {status && (
            <span
              className={`ml-auto px-2.5 py-1 rounded-lg text-[9px] font-mono font-bold uppercase border flex items-center gap-1 ${
                status.configured
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  : "bg-amber-500/10 text-amber-400 border-amber-500/20"
              }`}
            >
              {status.configured ? (
                <>
                  <CheckCircle2 className="w-3 h-3" /> AI Online
                </>
              ) : (
                <>
                  <AlertTriangle className="w-3 h-3" /> AI Not Configured
                </>
              )}
            </span>
          )}
        </div>
        <p className="text-[11px] text-slate-400 mt-3 leading-relaxed">
          Describe a medical/medicine-related situation or ask a question. The assistant provides
          general, educational information and does <span className="font-bold text-slate-300">not</span>{" "}
          replace a doctor or pharmacist.
        </p>
      </div>

      {/* Error display */}
      <AnimatePresence>
        {error && (
          <motion.div
            initial={{ opacity: 0, y: -5 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="p-3 bg-rose-950/30 border border-rose-500/30 rounded-xl flex items-start gap-2 text-xs text-rose-300"
          >
            <AlertTriangle className="w-4 h-4 text-rose-400 flex-shrink-0 mt-0.5" />
            <div className="flex-1">
              <span>{error}</span>
              <button
                onClick={() => setError(null)}
                className="ml-2 text-rose-400 hover:text-rose-200 cursor-pointer"
              >
                <X className="w-3.5 h-3.5 inline" />
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Chat / Analysis area */}
      <div
        ref={scrollRef}
        className="bg-[#080d1a] border border-teal-900/40 rounded-2xl p-4 space-y-4 max-h-[520px] overflow-y-auto"
      >
        {messages.length === 0 && !analysis ? (
          <div className="text-center py-10">
            <div className="p-3 bg-teal-500/10 rounded-2xl border border-teal-500/20 w-16 h-16 flex items-center justify-center mx-auto mb-4">
              <Bot className="w-8 h-8 text-teal-400" />
            </div>
            <p className="text-sm font-bold text-slate-200">Medicine Assistant Ready</p>
            <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto leading-relaxed">
              Describe your problem or ask a medicine-related question below, or upload a clear
              medicine photo of a strip, box, bottle, or label to have the product explained.
            </p>
            <div className="flex flex-wrap gap-2 justify-center mt-4">
              {["Explain a prescription", "Medicine side effects", "Drug interactions"].map((s) => (
                <button
                  key={s}
                  onClick={() => setInput(s)}
                  className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-slate-200 rounded-xl text-[11px] cursor-pointer transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((m, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className={`flex items-start gap-2.5 ${m.role === "user" ? "flex-row-reverse" : ""}`}
              >
                <div
                  className={`p-1.5 rounded-lg border flex-shrink-0 ${
                    m.role === "user"
                      ? "bg-teal-500/10 border-teal-500/20"
                      : "bg-slate-800/60 border-slate-700"
                  }`}
                >
                  {m.role === "user" ? (
                    <User className="w-3.5 h-3.5 text-teal-400" />
                  ) : (
                    <Bot className="w-3.5 h-3.5 text-slate-300" />
                  )}
                </div>
                <div
                  className={`max-w-[80%] px-3 py-2.5 rounded-xl text-xs leading-relaxed whitespace-pre-wrap ${
                    m.role === "user"
                      ? "bg-teal-500/10 border border-teal-500/20 text-teal-100"
                      : "bg-slate-900/60 border border-slate-800 text-slate-200"
                  }`}
                >
                  {m.content}
                </div>
              </motion.div>
            ))}
            {renderAnalysis()}
            {loading && (
              <div className="flex items-center gap-2 text-xs text-slate-400 px-1">
                <Loader2 className="w-4 h-4 animate-spin text-teal-400" />
                Medicine Assistant is thinking...
              </div>
            )}
          </>
        )}
      </div>

      {/* Input area */}
      <div className="bg-[#0a0f1d] border border-teal-800/40 rounded-2xl p-4 space-y-3">
        {/* Uploaded file preview */}
        <AnimatePresence>
          {selectedFile && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="flex items-center gap-2 p-2 bg-slate-900/60 border border-teal-800/40 rounded-xl text-xs"
            >
              <Paperclip className="w-3.5 h-3.5 text-teal-400" />
              <span className="text-slate-300 truncate flex-1">{selectedFile.name}</span>
              <span className="text-slate-500 font-mono text-[10px]">
                {(selectedFile.size / 1024).toFixed(0)} KB
              </span>
              <button
                onClick={() => setSelectedFile(null)}
                className="text-slate-500 hover:text-rose-400 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            placeholder="Ask about a medicine, upload a prescription, or upload a medicine photo..."
            className="flex-1 px-3 py-2.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-teal-500 outline-none"
            disabled={loading}
          />
          <button
            onClick={handleSend}
            disabled={loading}
            className="px-4 py-2.5 bg-teal-500 hover:bg-teal-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
            Send
          </button>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-[10px] text-slate-500 font-mono uppercase tracking-wider">OR</span>
          <div className="flex-1 border-t border-slate-800/50" />
          <button
            onClick={() => fileInputRef.current?.click()}
            className="flex items-center gap-2 px-3.5 py-2 bg-teal-900/30 hover:bg-teal-800/40 border border-teal-500/30 text-teal-300 rounded-xl text-xs font-bold cursor-pointer transition-colors"
          >
            <Upload className="w-3.5 h-3.5" />
            Upload Medicine Photo
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            onChange={(e) => handleFileSelect(e.target.files?.[0])}
            className="hidden"
          />
        </div>

        {selectedFile && (
          <button
            onClick={handleUpload}
            disabled={uploading}
            className="w-full py-2.5 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-2 cursor-pointer"
          >
            {uploading ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" /> Analyzing medicine photo...
              </>
            ) : (
              <>
                <FileSearch className="w-3.5 h-3.5" /> Analyze Medicine Photo
              </>
            )}
          </button>
        )}

        <p className="text-[9px] text-slate-500 font-mono leading-relaxed">
          Supported: JPG, JPEG, PNG, WEBP (max {MAX_SIZE_MB} MB). Images are analyzed temporarily and never stored.
          This assistant provides general information only — always confirm with a doctor or pharmacist.
        </p>
      </div>
    </div>
  );
}
