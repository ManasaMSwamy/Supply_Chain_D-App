import React from 'react';
export default function SpoilageRiskCard({ data }: { data: any }) {
  if (!data) return null;
  const unavailable = "Unavailable";
  return (
    <div className="spoilage-card">
      <h4>Spoilage Risk (Experimental)</h4>
      <p>Batch: {data.batch_number || data.batch_id || unavailable}</p>
      <p>Medicine: {data.medicine_name || unavailable}</p>
      <p>Cold-chain: {data.cold_chain?.status || unavailable}</p>
      <p>ML risk: {data.ml?.risk_category || unavailable}</p>
      <p>Probability: {data.ml?.risk_score ?? 'n/a'}</p>
      <p>Model: {data.model_version || unavailable}</p>
      <small>{data.limitations || "EXPERIMENTAL PREDICTION – NOT CONFIRMED MEDICINE SPOILAGE."}</small>
    </div>
  );
}
