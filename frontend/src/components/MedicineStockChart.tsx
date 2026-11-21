import React from "react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";

interface StockItem {
  batch_id: string;
  batch_number: string;
  available_quantity: number;
  received_quantity: number;
  dispatched_quantity: number;
  status: string;
}

interface MedicineStockChartProps {
  items: StockItem[];
  role: string;
}

export default function MedicineStockChart({ items, role }: MedicineStockChartProps) {
  if (!items || items.length === 0) {
    return <p className="text-xs font-mono text-slate-500 py-4 text-center">No stock data available for this medicine.</p>;
  }

  const data = items.map((i) => ({
    name: i.batch_number,
    Available: i.available_quantity ?? 0,
    Received: i.received_quantity ?? 0,
    Dispatched: i.dispatched_quantity ?? 0,
  }));

  const dispatchedLabel = role === "Hospital" ? "Consumed" : role === "Pharmacy" ? "Dispensed" : "Dispatched";

  return (
    <div className="w-full h-72">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 10 }} />
          <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
          <Tooltip
            contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#e2e8f0" }}
          />
          <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
          <Bar dataKey="Available" fill="#14b8a6" radius={[2, 2, 0, 0]} />
          {role !== "Manufacturer" && <Bar dataKey="Received" fill="#3b82f6" radius={[2, 2, 0, 0]} />}
          <Bar dataKey="Dispatched" name={dispatchedLabel} fill="#f59e0b" radius={[2, 2, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
