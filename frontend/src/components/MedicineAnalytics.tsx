import React, { useEffect, useState } from "react";
import MedicineSelector from "./MedicineSelector";
import MedicineStockChart from "./MedicineStockChart";
import MedicineTelemetryChart from "./MedicineTelemetryChart";
import MedicineExpiryChart from "./MedicineExpiryChart";
import MedicineSpoilageTrend from "./MedicineSpoilageTrend";

type Role = "Manufacturer" | "Distributor" | "Pharmacy" | "Hospital";

interface MedicineAnalyticsProps {
  token: string;
  role: Role;
}

export default function MedicineAnalytics({ token, role }: MedicineAnalyticsProps) {
  const [selectedMedicineId, setSelectedMedicineId] = useState("");
  const [selectedBatchId, setSelectedBatchId] = useState("");
  const [stockData, setStockData] = useState<any>(null);
  const [telemetryData, setTelemetryData] = useState<any>(null);
  const [expiryData, setExpiryData] = useState<any>(null);
  const [spoilageData, setSpoilageData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token || !selectedMedicineId) {
      setStockData(null);
      setTelemetryData(null);
      setExpiryData(null);
      setSpoilageData(null);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    const batchParam = selectedBatchId ? `&batch_id=${encodeURIComponent(selectedBatchId)}` : "";
    const batchParamQ = selectedBatchId ? `?batch_id=${encodeURIComponent(selectedBatchId)}` : "";
    const headers = { Authorization: `Bearer ${token}` };

    const fetchAll = async () => {
      try {
        const [stockRes, telRes, expRes, spoilRes] = await Promise.all([
          fetch(`/api/analytics/medicines/${encodeURIComponent(selectedMedicineId)}/stock${batchParamQ}`, { headers }),
          fetch(`/api/analytics/medicines/${encodeURIComponent(selectedMedicineId)}/telemetry?limit=200${batchParam}`, { headers }),
          fetch(`/api/analytics/medicines/${encodeURIComponent(selectedMedicineId)}/expiry${batchParamQ}`, { headers }),
          fetch(`/api/analytics/medicines/${encodeURIComponent(selectedMedicineId)}/spoilage-history${batchParamQ}`, { headers }),
        ]);

        const parse = async (res: Response) => {
          if (!res.ok) {
            const d = await res.json().catch(() => ({}));
            throw new Error(d?.detail || `Request failed (${res.status})`);
          }
          return res.json();
        };

        const [stock, tel, exp, spoil] = await Promise.all([
          parse(stockRes),
          parse(telRes),
          parse(expRes),
          parse(spoilRes),
        ]);

        if (!cancelled) {
          setStockData(stock);
          setTelemetryData(tel);
          setExpiryData(exp);
          setSpoilageData(spoil);
        }
      } catch (e: any) {
        if (!cancelled) setError(e?.message || "Failed to load analytics data.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchAll();
    return () => { cancelled = true; };
  }, [token, selectedMedicineId, selectedBatchId]);

  const showStock = role === "Manufacturer" || role === "Distributor" || role === "Pharmacy" || role === "Hospital";
  const showTelemetry = role === "Manufacturer" || role === "Distributor" || role === "Pharmacy" || role === "Hospital";
  const showExpiry = true;
  const showSpoilageHistory = role === "Manufacturer" || role === "Distributor" || role === "Pharmacy";

  return (
    <div className="space-y-5">
      <div className="bg-slate-950/40 border border-slate-800 rounded-2xl p-4">
        <h3 className="text-xs font-bold text-slate-300 uppercase tracking-wider mb-3">Medicine-wise Analytics</h3>
        <MedicineSelector
          token={token}
          selectedMedicineId={selectedMedicineId}
          selectedBatchId={selectedBatchId}
          onMedicineChange={setSelectedMedicineId}
          onBatchChange={setSelectedBatchId}
        />
      </div>

      {!selectedMedicineId && (
        <p className="text-xs font-mono text-slate-500 text-center py-6 bg-slate-950/30 border border-slate-800 rounded-xl">
          Select a medicine to view analytics.
        </p>
      )}

      {selectedMedicineId && loading && (
        <p className="text-xs font-mono text-slate-400 animate-pulse text-center py-6">Loading analytics...</p>
      )}

      {selectedMedicineId && error && (
        <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl">{error}</div>
      )}

      {selectedMedicineId && !loading && !error && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {showStock && (
            <div className="bg-slate-950/40 border border-slate-800 rounded-2xl p-4">
              <h4 className="text-[11px] font-bold text-slate-300 uppercase tracking-wider mb-2">Batch-wise Stock</h4>
              <MedicineStockChart items={stockData?.items || []} role={role} />
            </div>
          )}

          {showTelemetry && (
            <div className="bg-slate-950/40 border border-slate-800 rounded-2xl p-4">
              <h4 className="text-[11px] font-bold text-slate-300 uppercase tracking-wider mb-2">Temperature History</h4>
              <MedicineTelemetryChart
                items={telemetryData?.items || []}
                limits={telemetryData?.storage_limits || {}}
                type="temperature"
              />
            </div>
          )}

          {showTelemetry && (
            <div className="bg-slate-950/40 border border-slate-800 rounded-2xl p-4">
              <h4 className="text-[11px] font-bold text-slate-300 uppercase tracking-wider mb-2">Humidity History</h4>
              <MedicineTelemetryChart
                items={telemetryData?.items || []}
                limits={telemetryData?.storage_limits || {}}
                type="humidity"
              />
            </div>
          )}

          {showExpiry && (
            <div className="bg-slate-950/40 border border-slate-800 rounded-2xl p-4">
              <h4 className="text-[11px] font-bold text-slate-300 uppercase tracking-wider mb-2">Expiry Overview</h4>
              <MedicineExpiryChart categories={expiryData?.categories || {}} />
            </div>
          )}

          {showSpoilageHistory && (
            <div className="bg-slate-950/40 border border-slate-800 rounded-2xl p-4 lg:col-span-2">
              <h4 className="text-[11px] font-bold text-slate-300 uppercase tracking-wider mb-2">Spoilage-Risk History (Experimental)</h4>
              <MedicineSpoilageTrend
                available={!!spoilageData?.available}
                message={spoilageData?.message}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
