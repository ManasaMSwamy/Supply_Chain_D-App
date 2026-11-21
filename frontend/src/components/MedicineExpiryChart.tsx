import React from "react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, Cell } from "recharts";

interface ExpiryCategories {
  expired: number;
  expiring_30: number;
  expiring_60: number;
  expiring_90: number;
  more_than_90: number;
}

interface MedicineExpiryChartProps {
  categories: ExpiryCategories;
}

const COLORS: Record<string, string> = {
  "Expired": "#ef4444",
  "≤ 30 days": "#f97316",
  "31-60 days": "#f59e0b",
  "61-90 days": "#eab308",
  "> 90 days": "#22c55e",
};

export default function MedicineExpiryChart({ categories }: MedicineExpiryChartProps) {
  if (!categories) {
    return <p className="text-xs font-mono text-slate-500 py-4 text-center">No expiry data available for this medicine.</p>;
  }

  const data = [
    { name: "Expired", count: categories.expired ?? 0 },
    { name: "≤ 30 days", count: categories.expiring_30 ?? 0 },
    { name: "31-60 days", count: categories.expiring_60 ?? 0 },
    { name: "61-90 days", count: categories.expiring_90 ?? 0 },
    { name: "> 90 days", count: categories.more_than_90 ?? 0 },
  ];

  const total = data.reduce((s, d) => s + d.count, 0);
  if (total === 0) {
    return <p className="text-xs font-mono text-slate-500 py-4 text-center">No batch expiry data available for this medicine.</p>;
  }

  return (
    <div className="w-full h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 10 }} />
          <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} allowDecimals={false} />
          <Tooltip
            contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#e2e8f0" }}
            formatter={(value: any) => [`${value} batch(es)`, "Count"]}
          />
          <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
          <Bar dataKey="count" name="Batches" radius={[4, 4, 0, 0]}>
            {data.map((entry) => (
              <Cell key={entry.name} fill={COLORS[entry.name] || "#64748b"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
