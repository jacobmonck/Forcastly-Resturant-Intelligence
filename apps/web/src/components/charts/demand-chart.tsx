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

export interface DemandSeriesPoint {
  date: string;
  expected: number;
  low: number;
  high: number;
  actual?: number | null;
}

interface DemandChartProps {
  data: DemandSeriesPoint[];
  height?: number;
  showActual?: boolean;
}

/**
 * Forecast chart used on the main dashboard and forecast detail pages.
 * Renders:
 *
 *  - a low/high uncertainty band (Recharts Area on the `range` synthetic field)
 *  - the expected forecast as a solid line
 *  - optional historical actuals as a dashed line
 *
 * Recharts can't stack an Area between two arbitrary fields directly, so we
 * pre-compute `[low, high]` tuples and feed them as a single value Area.
 */
export function DemandChart({ data, height = 280, showActual = false }: DemandChartProps) {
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
          <YAxis
            tick={{ fontSize: 11 }}
            stroke="hsl(var(--muted-foreground))"
            width={40}
          />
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
          <defs>
            <linearGradient id="forecastBand" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="hsl(var(--chart-1))" stopOpacity={0.35} />
              <stop offset="100%" stopColor="hsl(var(--chart-1))" stopOpacity={0.04} />
            </linearGradient>
          </defs>
          <Area
            type="monotone"
            dataKey="range"
            stroke="none"
            fill="url(#forecastBand)"
            name="Forecast range"
          />
          <Line
            type="monotone"
            dataKey="expected"
            stroke="hsl(var(--chart-1))"
            strokeWidth={2.5}
            dot={false}
            name="Expected"
          />
          {showActual && (
            <Line
              type="monotone"
              dataKey="actual"
              stroke="hsl(var(--chart-2))"
              strokeDasharray="4 3"
              strokeWidth={2}
              dot={false}
              name="Actual"
              connectNulls
            />
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
