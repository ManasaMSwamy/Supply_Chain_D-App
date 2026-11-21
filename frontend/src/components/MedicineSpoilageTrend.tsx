import React from "react";

interface MedicineSpoilageTrendProps {
  available: boolean;
  message?: string;
}

export default function MedicineSpoilageTrend({ available, message }: MedicineSpoilageTrendProps) {
  if (!available) {
    return (
      <div className="p-4 bg-slate-950/40 border border-slate-800 rounded-xl text-center">
        <p className="text-xs font-mono text-slate-400 mb-1">No historical spoilage prediction records available.</p>
        {message && <p className="text-[10px] font-mono text-slate-500">{message}</p>}
        <p className="text-[10px] font-mono text-amber-400 mt-2 uppercase tracking-wider">
          EXPERIMENTAL PREDICTION – NOT CONFIRMED MEDICINE SPOILAGE.
        </p>
      </div>
    );
  }
  return null;
}
