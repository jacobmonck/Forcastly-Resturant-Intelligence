"use client";

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { formatDate } from "@/lib/formatters";

export interface BacktestSeriesPoint {
  date: string;
  actual: number;
  expected: number;
  low: number;
  high: number;
}

interface Props {
  data: BacktestSeriesPoint[];
  height?: number;
}

/** Actual vs predicted with optional low/high range. */
export function BacktestChart({ data, height = 300 }: Props) {
  const series = data.map((p) => ({ ...p, range: [p.low, p.high] as [number, number] }));
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer>
        <ComposedChart data={series} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="2 4" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11 }}
            tickFormatter={(v) => formatDate(v, "MMM d")}
            stroke="hsl(var(--muted-foreground))"
          />
          <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" width={40} />
          <Tooltip
            contentStyle={{
              background: "hsl(var(--popover))",
              border: "1px solid hsl(var(--border))",
              borderRadius: 6,
              fontSize: 12,
            }}
            formatter={(value, name) => {
              if (Array.isArray(value)) {
                const lo = Number(value[0]).toFixed(1);
                const hi = Number(value[1]).toFixed(1);
                return [`${lo} – ${hi}`, name];
              }
              return [Number(value).toFixed(1), name];
            }}
            labelFormatter={(label) => formatDate(label, "PPP")}
          />
          <Area
            type="monotone"
            dataKey="range"
            stroke="none"
            fill="hsl(var(--primary))"
            fillOpacity={0.1}
            name="Predicted range"
          />
          <Line
            type="monotone"
            dataKey="expected"
            stroke="hsl(var(--primary))"
            strokeWidth={2}
            dot={false}
            name="Predicted"
          />
          <Line
            type="monotone"
            dataKey="actual"
            stroke="hsl(var(--foreground))"
            strokeWidth={2}
            dot={{ r: 2 }}
            name="Actual"
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
