import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../lib/api";
import type { Forecast72hPayload, Station } from "../types";
import { fmtNum, formatShortHourIST, formatTimeIST } from "../lib/aqi";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "../components/ui/primitives";
import { ForecastChart } from "../components/charts/ForecastChart";

type MetricKey = "aqi" | "pm25" | "pm10" | "nox" | "o3";

const METRICS: Array<{ key: MetricKey; label: string; unit: string; color: string }> = [
  { key: "aqi", label: "AQI", unit: "NAQI", color: "#22d3ee" },
  { key: "pm25", label: "PM2.5", unit: "µg/m³", color: "#f87171" },
  { key: "pm10", label: "PM10", unit: "µg/m³", color: "#fb923c" },
  { key: "nox", label: "NOx", unit: "µg/m³", color: "#a78bfa" },
  { key: "o3", label: "O₃", unit: "µg/m³", color: "#34d399" },
];

export const ForecastPage: React.FC = () => {
  const [stations, setStations] = useState<Station[]>([]);
  const [stationCode, setStationCode] = useState("DL_ITO");
  const [metric, setMetric] = useState<MetricKey>("pm25");
  const [data, setData] = useState<Forecast72hPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [startDate, setStartDate] = useState("");

  useEffect(() => {
    api.getStations().then((res) => setStations(res.stations)).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .getForecast72h(stationCode)
      .then((res) => {
        setData(res);
        if (res.hourly.length && !startDate) {
          setStartDate(res.hourly[0].valid_at.slice(0, 10));
        }
      })
      .finally(() => setLoading(false));
  }, [stationCode]);

  const activeMeta = METRICS.find((m) => m.key === metric)!;
  const filteredHourly = data?.hourly
    ? startDate
      ? data.hourly.filter((h) => h.valid_at.slice(0, 10) >= startDate)
      : data.hourly
    : [];

  // Build observed vs predicted continuity series
  const comparisonData = [
    ...(data?.observed_comparison || []).slice(-18).map((o) => ({
      time: formatShortHourIST(o.observed_at),
      observed: o[metric],
      predicted: null as number | null,
    })),
    ...(filteredHourly || []).slice(0, 48).map((f) => ({
      time: formatShortHourIST(f.valid_at),
      observed: null as number | null,
      predicted: f[metric],
    })),
  ];

  const handleDownloadCsv = () => {
    window.open(`/api/forecast/72h?station_code=${encodeURIComponent(stationCode)}&format=csv`, "_blank");
  };

  return (
    <div className="space-y-5">
      {/* Controls */}
      <Card className="p-4 flex flex-wrap items-end gap-4 justify-between">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
              Monitoring Station
            </label>
            <select
              value={stationCode}
              onChange={(e) => setStationCode(e.target.value)}
              className="bg-navy-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
            >
              {stations.map((s) => (
                <option key={s.station_code} value={s.station_code}>
                  {s.city} — {s.name} ({s.agency})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
              Forecast Start Date
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="bg-navy-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
            />
          </div>

          <div>
            <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
              Pollutant / Index
            </label>
            <div className="flex rounded-lg border border-slate-700 bg-navy-950 p-0.5">
              {METRICS.map((m) => (
                <button
                  key={m.key}
                  onClick={() => setMetric(m.key)}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                    metric === m.key
                      ? "bg-cyan-500/20 text-cyan-200 border border-cyan-500/40"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <Button variant="primary" size="sm" onClick={handleDownloadCsv} disabled={!data?.hourly?.length}>
          <Download className="w-3.5 h-3.5" />
          Download CSV
        </Button>
      </Card>

      {/* Horizon Segment Cards */}
      {data && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            { title: "0–24 Hour Forecast", seg: data.segments.h0_24, badge: "Short-range" },
            { title: "24–48 Hour Forecast", seg: data.segments.h24_48, badge: "Medium-range" },
            { title: "48–72 Hour Forecast", seg: data.segments.h48_72, badge: "Extended" },
          ].map(({ title, seg, badge }) => (
            <Card key={title} className="p-4">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold text-slate-100">{title}</span>
                <Badge variant="cyan">{badge}</Badge>
              </div>
              <div className="grid grid-cols-3 gap-2 text-center font-mono">
                <div className="rounded-lg bg-navy-950 p-2 border border-slate-800">
                  <div className="text-[10px] text-slate-400">Avg AQI</div>
                  <div className="text-sm font-bold text-cyan-300">{fmtNum(seg?.avg_aqi, 0)}</div>
                </div>
                <div className="rounded-lg bg-navy-950 p-2 border border-slate-800">
                  <div className="text-[10px] text-slate-400">Peak AQI</div>
                  <div className="text-sm font-bold text-orange-300">{fmtNum(seg?.peak_aqi, 0)}</div>
                </div>
                <div className="rounded-lg bg-navy-950 p-2 border border-slate-800">
                  <div className="text-[10px] text-slate-400">PM2.5</div>
                  <div className="text-sm font-bold text-rose-300">{fmtNum(seg?.avg_pm25, 1)}</div>
                </div>
                <div className="rounded-lg bg-navy-950 p-2 border border-slate-800">
                  <div className="text-[10px] text-slate-400">PM10</div>
                  <div className="text-sm font-bold text-amber-300">{fmtNum(seg?.avg_pm10, 1)}</div>
                </div>
                <div className="rounded-lg bg-navy-950 p-2 border border-slate-800">
                  <div className="text-[10px] text-slate-400">Min PBL</div>
                  <div className="text-sm font-bold text-slate-200">{fmtNum(seg?.min_pbl_m, 0)}m</div>
                </div>
                <div className="rounded-lg bg-navy-950 p-2 border border-slate-800">
                  <div className="text-[10px] text-slate-400">Wind</div>
                  <div className="text-sm font-bold text-sky-300">{fmtNum(seg?.avg_wind_ms, 1)}</div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Main Forecast Chart with CI */}
      <Card>
        <CardHeader>
          <CardTitle>
            {activeMeta.label} 72-Hour Forecast with 80% Uncertainty Band ({data?.station.name || stationCode})
          </CardTitle>
          <Badge variant="slate">
            {data?.model_name || "—"} • {data?.coupling_mode || "—"}
          </Badge>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="h-[260px] flex items-center justify-center text-xs text-slate-400">Loading forecast...</div>
          ) : (
            <ForecastChart
              data={filteredHourly}
              metric={metric}
              color={activeMeta.color}
              unit={activeMeta.unit}
              height={260}
            />
          )}
        </CardContent>
      </Card>

      {/* Observed vs Predicted Overlay */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Observations vs. Coupled Forecast ({activeMeta.label})</CardTitle>
          <Badge variant="green">Continuity Check</Badge>
        </CardHeader>
        <CardContent>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={comparisonData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis dataKey="time" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={36} tickLine={false} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} tickLine={false} width={44} />
              <Tooltip
                contentStyle={{ backgroundColor: "rgba(9,18,36,0.96)", border: "1px solid #1e3a5f", borderRadius: 8, fontSize: 12 }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="observed" name="Observed (CAMS)" stroke="#fbbf24" strokeWidth={2.2} dot={false} connectNulls={false} />
              <Line type="monotone" dataKey="predicted" name="Predicted (Coupled)" stroke={activeMeta.color} strokeWidth={2.2} strokeDasharray="5 3" dot={false} connectNulls={false} />
            </LineChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      {/* Hourly Table */}
      <Card>
        <CardHeader>
          <CardTitle>Hourly Pollutant & Meteorological Forecast Table</CardTitle>
          <Badge variant="slate">{filteredHourly.length} hours</Badge>
        </CardHeader>
        <CardContent className="overflow-x-auto max-h-[380px]">
          <table className="w-full text-xs font-mono">
            <thead className="sticky top-0 bg-navy-900 text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 px-2 text-left">Hr</th>
                <th className="py-2 px-2 text-left">Valid Time (IST)</th>
                <th className="py-2 px-2 text-right">AQI</th>
                <th className="py-2 px-2 text-right">PM2.5</th>
                <th className="py-2 px-2 text-right">PM10</th>
                <th className="py-2 px-2 text-right">NOx</th>
                <th className="py-2 px-2 text-right">O₃</th>
                <th className="py-2 px-2 text-right">Temp °C</th>
                <th className="py-2 px-2 text-right">RH %</th>
                <th className="py-2 px-2 text-right">Wind m/s</th>
                <th className="py-2 px-2 text-right">PBL m</th>
                <th className="py-2 px-2 text-right">ΔPM2.5</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {filteredHourly.map((row) => (
                <tr key={row.horizon_hour} className="hover:bg-navy-800/50">
                  <td className="py-1.5 px-2 text-cyan-300">+{row.horizon_hour}h</td>
                  <td className="py-1.5 px-2 text-slate-300 whitespace-nowrap">{formatTimeIST(row.valid_at)}</td>
                  <td className="py-1.5 px-2 text-right font-semibold">{fmtNum(row.aqi, 0)}</td>
                  <td className="py-1.5 px-2 text-right text-rose-300">{fmtNum(row.pm25, 1)}</td>
                  <td className="py-1.5 px-2 text-right text-orange-300">{fmtNum(row.pm10, 1)}</td>
                  <td className="py-1.5 px-2 text-right text-violet-300">{fmtNum(row.nox, 1)}</td>
                  <td className="py-1.5 px-2 text-right text-emerald-300">{fmtNum(row.o3, 1)}</td>
                  <td className="py-1.5 px-2 text-right">{fmtNum(row.temperature_c, 1)}</td>
                  <td className="py-1.5 px-2 text-right">{fmtNum(row.humidity_pct, 0)}</td>
                  <td className="py-1.5 px-2 text-right">{fmtNum(row.wind_speed_ms, 1)}</td>
                  <td className="py-1.5 px-2 text-right text-cyan-200">{fmtNum(row.pbl_height_m, 0)}</td>
                  <td className="py-1.5 px-2 text-right text-slate-300">
                    {row.coupling_delta_pm25 != null
                      ? `${row.coupling_delta_pm25 >= 0 ? "+" : ""}${row.coupling_delta_pm25.toFixed(1)}`
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
};
