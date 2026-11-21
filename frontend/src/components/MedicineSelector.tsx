import React, { useEffect, useState } from "react";

interface Medicine {
  id: string;
  name: string;
  generic_name?: string | null;
  code?: string;
}

interface Batch {
  id: string;
  batch_number: string;
  quantity: number;
  status: string;
  manufacture_date?: string | null;
  expiry_date?: string | null;
}

interface MedicineSelectorProps {
  token: string;
  selectedMedicineId: string;
  selectedBatchId: string;
  onMedicineChange: (medicineId: string) => void;
  onBatchChange: (batchId: string) => void;
}

export default function MedicineSelector({
  token,
  selectedMedicineId,
  selectedBatchId,
  onMedicineChange,
  onBatchChange,
}: MedicineSelectorProps) {
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [loadingMeds, setLoadingMeds] = useState(false);
  const [loadingBatches, setLoadingBatches] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    setLoadingMeds(true);
    setError(null);
    fetch("/api/analytics/medicines", {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (!res.ok) {
          const d = await res.json().catch(() => ({}));
          throw new Error(d?.detail || "Failed to load medicines.");
        }
        return res.json();
      })
      .then((data) => {
        if (!cancelled) setMedicines(Array.isArray(data) ? data : []);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message || "Failed to load medicines.");
      })
      .finally(() => {
        if (!cancelled) setLoadingMeds(false);
      });
    return () => { cancelled = true; };
  }, [token]);

  useEffect(() => {
    if (!token || !selectedMedicineId) {
      setBatches([]);
      onBatchChange("");
      return;
    }
    let cancelled = false;
    setLoadingBatches(true);
    fetch(`/api/analytics/medicines/${encodeURIComponent(selectedMedicineId)}/batches`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (!res.ok) {
          const d = await res.json().catch(() => ({}));
          throw new Error(d?.detail || "Failed to load batches.");
        }
        return res.json();
      })
      .then((data) => {
        if (!cancelled) setBatches(Array.isArray(data) ? data : []);
      })
      .catch(() => {
        if (!cancelled) setBatches([]);
      })
      .finally(() => {
        if (!cancelled) setLoadingBatches(false);
      });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedMedicineId]);

  if (loadingMeds) {
    return <p className="text-xs font-mono text-slate-400 animate-pulse py-2">Loading medicines...</p>;
  }
  if (error) {
    return <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl">{error}</div>;
  }
  if (medicines.length === 0) {
    return <p className="text-xs font-mono text-slate-500 py-2">No medicines available for analytics.</p>;
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <div>
        <label className="text-[10px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1">
          Select Medicine
        </label>
        <select
          value={selectedMedicineId}
          onChange={(e) => {
            onMedicineChange(e.target.value);
            onBatchChange("");
          }}
          className="w-full p-2.5 bg-slate-950 border border-slate-800 text-slate-200 text-xs font-mono rounded-xl focus:outline-none focus:border-slate-600 cursor-pointer"
        >
          <option value="">-- Choose medicine --</option>
          {medicines.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}{m.generic_name ? ` (${m.generic_name})` : ""}{m.code ? ` [${m.code}]` : ""}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label className="text-[10px] font-mono uppercase tracking-wider text-slate-500 font-bold block mb-1">
          Filter by Batch (optional)
        </label>
        <select
          value={selectedBatchId}
          onChange={(e) => onBatchChange(e.target.value)}
          disabled={!selectedMedicineId || loadingBatches}
          className="w-full p-2.5 bg-slate-950 border border-slate-800 text-slate-200 text-xs font-mono rounded-xl focus:outline-none focus:border-slate-600 cursor-pointer disabled:opacity-50"
        >
          <option value="">All batches</option>
          {batches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.batch_number} (qty: {b.quantity})
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
