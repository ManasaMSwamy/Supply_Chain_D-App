import React from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
} from "recharts";

interface TelemetryItem {
  batch_id: string;
  timestamp: string | null;
  temperature: number | null;
  humidity: number | null;
  device_id: string;
}

interface StorageLimits {
  min_temp: number | null;
  max_temp: number | null;
  min_humidity: number | null;
  max_humidity: number | null;
}

interface MedicineTelemetryChartProps {
  items: TelemetryItem[];
  limits: StorageLimits;
  type: "temperature" | "humidity";
}

export default function MedicineTelemetryChart({ items, limits, type }: MedicineTelemetryChartProps) {
  if (!items || items.length === 0) {
    return <p className="text-xs font-mono text-slate-500 py-4 text-center">No {type} data available for this medicine.</p>;
  }

  const data = items.map((i) => ({
    time: i.timestamp ? new Date(i.timestamp).toLocaleString() : "N/A",
    value: type === "temperature" ? i.temperature : i.humidity,
  }));

  const isTemp = type === "temperature";
  const minLimit = isTemp ? limits.min_temp : limits.min_humidity;
  const maxLimit = isTemp ? limits.max_temp : limits.max_humidity;
  const unit = isTemp ? "°C" : "%";
  const color = isTemp ? "#ef4444" : "#3b82f6";
  const label = isTemp ? "Temperature" : "Humidity";

  return (
    <div className="w-full h-72">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey="time" tick={{ fill: "#94a3b8", fontSize: 9 }} interval="preserveStartEnd" minTickGap={30} />
          <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} unit={unit} />
          <Tooltip
            contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#e2e8f0" }}
            formatter={(value: any) => [`${value ?? "N/A"} ${unit}`, label]}
          />
          <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
          {minLimit != null && (
            <ReferenceLine y={minLimit} stroke="#22c55e" strokeDasharray="4 4" label={{ value: `Min ${minLimit}${unit}`, fill: "#22c55e", fontSize: 10 }} />
          )}
          {maxLimit != null && (
            <ReferenceLine y={maxLimit} stroke="#22c55e" strokeDasharray="4 4" label={{ value: `Max ${maxLimit}${unit}`, fill: "#22c55e", fontSize: 10 }} />
          )}
          <Line type="monotone" dataKey="value" name={label} stroke={color} strokeWidth={2} dot={{ r: 2 }} activeDot={{ r: 4 }} connectNulls={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
