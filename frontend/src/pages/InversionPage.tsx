import React, { useEffect, useState } from "react";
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
import type { InversionCurrent } from "../types";
import { fmtNum, formatShortHourIST, formatTimeIST, inversionBadgeClass } from "../lib/aqi";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyNotice, MetricTile } from "../components/ui/primitives";

const CITIES = ["Delhi", "Noida", "Greater Noida", "Ghaziabad", "Gurugram", "Faridabad"];

export const InversionPage: React.FC = () => {
  const [city, setCity] = useState("Delhi");
  const [thresholds, setThresholds] = useState({ weak: 0.0, moderate: 0.4, strong: 0.9 });
  const [current, setCurrent] = useState<InversionCurrent | null>(null);
  const [history, setHistory] = useState<any[]>([]);

  useEffect(() => {
    api
      .getInversionCurrent({
        city,
        weak: thresholds.weak,
        moderate: thresholds.moderate,
        strong: thresholds.strong,
      })
      .then(setCurrent)
      .catch(() => {});
  }, [city, thresholds]);

  useEffect(() => {
    api
      .getInversionHistory(city)
      .then((res) =>
        setHistory(
          res.history.map((h) => ({
            label: formatShortHourIST(h.observed_at),
            strength: h.inversion_strength_c_per_100m,
            pbl: h.pbl_height_m,
            acc: h.accumulation_index,
          }))
        )
      )
      .catch(() => {});
  }, [city]);

  const profileData = (current?.profile || []).map((p) => ({
    height_m: p.height_m,
    temp_c: p.temp_c,
    pressure: p.pressure_hpa,
    type: p.data_type,
  }));

  return (
    <div className="space-y-5">
      <EmptyNotice
        tone="warn"
        title="Measurement Transparency: Vertical Atmospheric Profile"
        body={
          current?.measurement_note ||
          "Vertical temperature levels use NWP pressure-level forecasts (950/925/850 hPa) combined with parameterized near-surface interpolation; they are NOT direct radiosonde measurements."
        }
      />

      {/* City + Configurable Thresholds */}
      <Card className="p-4 flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">City</label>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="bg-navy-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          {[
            ["weak", "Weak > (°C/100m)"],
            ["moderate", "Moderate ≥"],
            ["strong", "Strong ≥"],
          ].map(([key, label]) => (
            <div key={key}>
              <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">{label}</label>
              <input
                type="number"
                step="0.05"
                value={thresholds[key as keyof typeof thresholds]}
                onChange={(e) =>
                  setThresholds((prev) => ({ ...prev, [key]: parseFloat(e.target.value) || 0 }))
                }
                className="w-28 bg-navy-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-100"
              />
            </div>
          ))}
        </div>

        {current && (
          <div className="flex items-center gap-2">
            <span className={`text-xs px-3 py-1 rounded-full border font-semibold ${inversionBadgeClass(current.classification)}`}>
              {current.classification}
            </span>
            <Badge variant="slate">{formatTimeIST(current.observed_at)}</Badge>
          </div>
        )}
      </Card>

      {/* KPI Tiles */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <MetricTile label="Surface Temp" value={fmtNum(current?.surface_temp_c, 1)} unit="°C" accent="#fb923c" />
        <MetricTile label="Inv. Top Temp" value={fmtNum(current?.inversion_top_temp_c, 1)} unit="°C" accent="#fbbf24" />
        <MetricTile label="Inversion Top" value={fmtNum(current?.inversion_top_m, 0)} unit="m AGL" accent="#a78bfa" />
        <MetricTile label="Inv. Strength" value={fmtNum(current?.inversion_strength_c_per_100m, 2)} unit="°C/100m" accent="#f472b6" />
        <MetricTile label="Est. PBL Height" value={fmtNum(current?.pbl_height_m, 0)} unit="m" accent="#22d3ee" />
        <MetricTile label="Accumulation Idx" value={fmtNum(current?.accumulation_index, 0)} unit="/100" sub={current?.stability_class || ""} accent="#f87171" />
      </div>

      {/* Vertical Profile + History */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Vertical Temperature Profile (Temperature vs Altitude AGL)</CardTitle>
            <Badge variant="amber">Estimated / NWP</Badge>
          </CardHeader>
          <CardContent>
            {profileData.length ? (
              <ResponsiveContainer width="100%" height={290}>
                <LineChart
                  data={profileData}
                  layout="vertical"
                  margin={{ top: 10, right: 20, left: 10, bottom: 10 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis
                    type="number"
                    dataKey="temp_c"
                    domain={["auto", "auto"]}
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
                    label={{ value: "Temperature (°C)", position: "insideBottom", offset: -4, fill: "#94a3b8", fontSize: 11 }}
                  />
                  <YAxis
                    type="number"
                    dataKey="height_m"
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
                    label={{ value: "Altitude (m AGL)", angle: -90, position: "insideLeft", fill: "#94a3b8", fontSize: 11 }}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: "rgba(9,18,36,0.96)", border: "1px solid #1e3a5f", borderRadius: 8, fontSize: 11 }}
                    formatter={(val: any, _n: string, item: any) => [
                      `${val} °C (${item.payload.pressure} hPa • ${item.payload.type})`,
                      "Temp",
                    ]}
                    labelFormatter={(h) => `${h} m AGL`}
                  />
                  <Line type="monotone" dataKey="temp_c" stroke="#f472b6" strokeWidth={2.5} dot={{ r: 4, fill: "#f472b6" }} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[290px] flex items-center justify-center text-xs text-slate-400">No vertical profile loaded.</div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Inversion Strength & Accumulation History</CardTitle>
            <Badge variant="cyan">{city}</Badge>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={290}>
              <LineChart data={history} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={35} tickLine={false} />
                <YAxis yAxisId="left" tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis yAxisId="right" orientation="right" tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: "rgba(9,18,36,0.96)", border: "1px solid #1e3a5f", borderRadius: 8, fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line yAxisId="left" type="monotone" dataKey="strength" name="dT/dz (°C/100m)" stroke="#f472b6" strokeWidth={2} dot={false} />
                <Line yAxisId="right" type="monotone" dataKey="acc" name="Accumulation (0-100)" stroke="#fb923c" strokeWidth={1.8} dot={false} />
                <Line yAxisId="right" type="monotone" dataKey="pbl" name="PBL (m)" stroke="#22d3ee" strokeWidth={1.5} strokeDasharray="4 2" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Atmospheric Level Breakdown Table */}
      <Card>
        <CardHeader>
          <CardTitle>Atmospheric Level Diagnostics (Bulk Richardson: {fmtNum(current?.richardson_bulk, 3)})</CardTitle>
          <Badge variant="slate">{current?.source || "—"}</Badge>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-xs font-mono">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 text-left">Altitude (m AGL)</th>
                <th className="py-2 text-right">Pressure (hPa)</th>
                <th className="py-2 text-right">Temperature (°C)</th>
                <th className="py-2 text-left pl-4">Data Classification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(current?.profile || []).map((lvl) => (
                <tr key={lvl.height_m}>
                  <td className="py-1.5 text-cyan-200">{lvl.height_m} m</td>
                  <td className="py-1.5 text-right text-slate-300">{lvl.pressure_hpa}</td>
                  <td className="py-1.5 text-right text-amber-300">{lvl.temp_c} °C</td>
                  <td className="py-1.5 pl-4">
                    <Badge variant={lvl.data_type.includes("nwp") ? "cyan" : "amber"}>{lvl.data_type}</Badge>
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
