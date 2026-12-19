import React from "react";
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
import type { ForecastPoint } from "../../types";
import { formatShortHourIST } from "../../lib/aqi";

interface Props {
  data: ForecastPoint[];
  metric: "aqi" | "pm25" | "pm10" | "nox" | "o3";
  color: string;
  unit: string;
  height?: number;
  showBand?: boolean;
}

export const ForecastChart: React.FC<Props> = ({
  data,
  metric,
  color,
  unit,
  height = 220,
  showBand = true,
}) => {
  const lowerKey = `${metric}_lower` as keyof ForecastPoint;
  const upperKey = `${metric}_upper` as keyof ForecastPoint;

  const chartData = data.map((d) => {
    const val = d[metric];
    const lo = d[lowerKey] as number | null;
    const hi = d[upperKey] as number | null;
    return {
      label: formatShortHourIST(d.valid_at),
      hour: `+${d.horizon_hour}h`,
      value: val,
      bandBase: lo ?? val,
      bandWidth: lo != null && hi != null ? Math.max(0, Number((hi - lo).toFixed(2))) : 0,
      lower: lo,
      upper: hi,
    };
  });

  if (!chartData.length) {
    return (
      <div
        className="flex items-center justify-center text-xs text-slate-400 border border-dashed border-slate-800 rounded-lg"
        style={{ height }}
      >
        No forecast data available yet. Wait for initial sync or click Refresh Data.
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
        <XAxis
          dataKey="label"
          tick={{ fill: "#94a3b8", fontSize: 10 }}
          interval="preserveStartEnd"
          minTickGap={42}
          axisLine={{ stroke: "#1e293b" }}
          tickLine={false}
        />
        <YAxis
          tick={{ fill: "#94a3b8", fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          width={48}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: "rgba(9, 18, 36, 0.96)",
            border: "1px solid #1e3a5f",
            borderRadius: "8px",
            fontSize: "12px",
            color: "#e2e8f0",
          }}
          formatter={(value: any, name: string, item: any) => {
            if (name === "bandBase" || name === "bandWidth") return [null, null];
            if (name === "Forecast") {
              const p = item.payload;
              const ci =
                p.lower != null && p.upper != null
                  ? ` (CI: ${p.lower.toFixed(1)}–${p.upper.toFixed(1)} ${unit})`
                  : "";
              return [`${Number(value).toFixed(1)} ${unit}${ci}`, "Forecast"];
            }
            return [value, name];
          }}
          labelFormatter={(label, payload) => {
            const h = payload?.[0]?.payload?.hour || "";
            return `${label} (${h})`;
          }}
        />
        {showBand && (
          <>
            <Area
              type="monotone"
              dataKey="bandBase"
              stackId="ci"
              stroke="none"
              fill="transparent"
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="bandWidth"
              stackId="ci"
              stroke="none"
              fill={color}
              fillOpacity={0.14}
              isAnimationActive={false}
            />
          </>
        )}
        <Line
          name="Forecast"
          type="monotone"
          dataKey="value"
          stroke={color}
          strokeWidth={2.2}
          dot={false}
          activeDot={{ r: 4, fill: color }}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
};
