import React, { useState, useEffect, useCallback } from "react";
import SpoilageRiskCard from "../../../../src/components/SpoilageRiskCard";

interface BatchItem {
  id: string;
  batch_number?: string | null;
  medicine_name?: string | null;
  manufacturer_id?: string | null;
  current_owner_id?: string | null;
}

interface ManufacturerSpoilageSectionProps {
  p: any;
}

export default function ManufacturerSpoilageSection({ p }: ManufacturerSpoilageSectionProps) {
  const [batches, setBatches] = useState<BatchItem[]>([]);
  const [selectedBatchId, setSelectedBatchId] = useState<string>("");
  const [prediction, setPrediction] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const token = p?.token ?? null;
  const userId = p?.user?.id ?? null;

  const authorizedBatches = useCallback(() => {
    if (!Array.isArray(p?.batches)) return [];
    return p.batches.filter((b: any) =>
      b.manufacturer_id === userId || b.current_owner_id === userId
    );
  }, [p?.batches, userId]);

  useEffect(() => {
    setBatches(authorizedBatches());
    if (selectedBatchId && !batches.find((b) => b.id === selectedBatchId)) {
      setSelectedBatchId("");
    }
  }, [p?.batches, authorizedBatches, selectedBatchId]);

  const fetchPrediction = useCallback(async (batchId: string) => {
    setPrediction(null);
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`/api/batches/${encodeURIComponent(batchId)}/spoilage-prediction`, {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      });
      if (!res.ok) {
        throw new Error(`Prediction API returned ${res.status}`);
      }
      const data = await res.json();
      setPrediction(data);
    } catch (err: any) {
      setPrediction(null);
      setError(err?.message || "Prediction request failed");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    if (selectedBatchId) {
      fetchPrediction(selectedBatchId);
    }
  }, [selectedBatchId, fetchPrediction]);

  return (
    <div className="bg-[#081512] border border-emerald-900/40 rounded-3xl p-4">
      <h3 className="text-emerald-300 font-bold mb-2">Experimental Spoilage Prediction</h3>
      <p className="text-xs text-slate-400 mb-3">EXPERIMENTAL PREDICTION – NOT CONFIRMED MEDICINE SPOILAGE.</p>

      <div className="mb-3">
        <label className="text-xs text-slate-400 block mb-1">Select batch</label>
        <select
          value={selectedBatchId || ""}
          onChange={(e) => setSelectedBatchId(e.target.value)}
          className="w-full p-2 bg-black text-white rounded border border-emerald-800"
        >
          <option value="">Select batch</option>
          {batches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.batch_number || b.id}
            </option>
          ))}
        </select>
      </div>

      {loading && <p className="text-xs text-emerald-400 mb-3">Loading prediction...</p>}
      {error && (
        <div className="mb-3 p-2 rounded bg-rose-900/20 border border-rose-500/40 text-xs text-rose-300">
          {error}
          <button
            onClick={() => {
              if (selectedBatchId) fetchPrediction(selectedBatchId);
            }}
            className="ml-2 text-xs underline text-cyan-400"
          >
            Retry
          </button>
        </div>
      )}

      {selectedBatchId && !loading && !error && prediction && <SpoilageRiskCard data={prediction} />}

      {!selectedBatchId && !loading && !error && (
        <p className="text-xs text-slate-500 mb-3">No batch selected.</p>
      )}
    </div>
  );
}
