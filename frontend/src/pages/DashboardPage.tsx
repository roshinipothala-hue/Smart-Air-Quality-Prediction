import React from "react";
import {
  Activity,
  CloudFog,
  Compass,
  Droplets,
  Gauge,
  Layers,
  Sun,
  Thermometer,
  Wind,
} from "lucide-react";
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
import type { DashboardPayload } from "../types";
import {
  aqiBadgeClasses,
  aqiColor,
  fmtNum,
  formatShortHourIST,
  formatTimeIST,
  inversionBadgeClass,
} from "../lib/aqi";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyNotice, MetricTile } from "../components/ui/primitives";
import { ForecastChart } from "../components/charts/ForecastChart";

export const DashboardPage: React.FC<{ data: DashboardPayload | null; loading: boolean }> = ({
  data,
  loading,
}) => {
  if (loading && !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 animate-pulse">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="h-28 rounded-xl bg-navy-900 border border-slate-800" />
        ))}
      </div>
    );
  }
  if (!data || !data.current) {
    return (
      <EmptyNotice
        tone="warn"
        title="Waiting for live environmental observations"
        body="Backend is ingesting initial Open-Meteo weather and CAMS air-quality records. Click Refresh Data or wait a few seconds."
      />
    );
  }

  const c = data.current;
  const ms = data.model_status;
  const metChartData = data.forecast_72h.map((d) => ({
    label: formatShortHourIST(d.valid_at),
    temp: d.temperature_c,
    pbl: d.pbl_height_m != null ? Number((d.pbl_height_m / 25).toFixed(1)) : null,
    pblRaw: d.pbl_height_m,
    wind: d.wind_speed_ms,
    solar: d.solar_radiation_wm2 != null ? Number((d.solar_radiation_wm2 / 20).toFixed(1)) : null,
    solarRaw: d.solar_radiation_wm2,
  }));

  return (
    <div className="space-y-5">
      {/* Status & Timestamp Banner */}
      <Card className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-slate-800">
        <div className="flex flex-wrap items-center gap-3">
          <div
            className="w-16 h-16 rounded-2xl flex flex-col items-center justify-center border font-mono shrink-0"
            style={{
              backgroundColor: `${aqiColor(c.aqi)}1a`,
              borderColor: `${aqiColor(c.aqi)}55`,
            }}
          >
            <span className="text-[10px] uppercase tracking-wider text-slate-300">AQI</span>
            <span className="text-xl font-bold leading-none mt-0.5" style={{ color: aqiColor(c.aqi) }}>
              {fmtNum(c.aqi, 0)}
            </span>
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-base font-bold text-slate-50">
                {data.station.name} ({data.station.city})
              </span>
              <span className={`text-[11px] px-2.5 py-0.5 rounded-full border font-semibold ${aqiBadgeClasses(c.aqi)}`}>
                {c.aqi_category}
              </span>
              <span className={`text-[11px] px-2.5 py-0.5 rounded-full border font-medium ${inversionBadgeClass(c.inversion_classification)}`}>
                {c.inversion_classification}
              </span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-400">
              <span>Dominant: <strong className="text-slate-200">{c.dominant_pollutant || "—"}</strong></span>
              <span>Source: <strong className="text-cyan-300">{c.data_source}</strong></span>
              <span>Stability: <strong className="text-slate-200">{c.stability_class}</strong></span>
              <span>Model: <strong className="text-slate-200">{ms.active_model}</strong></span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
          <Badge variant="cyan">Obs: {formatTimeIST(data.timestamps.last_data_update)}</Badge>
          <Badge variant="slate">Fcst: {formatTimeIST(data.timestamps.forecast_generated_at)}</Badge>
          <Badge variant={ms.coupling_mode === "wrf_chem" ? "green" : "amber"}>
            <Layers className="w-3 h-3" />
            {ms.coupling_mode === "wrf_chem" ? "WRF-Chem" : "Physics-Guided ML Coupling"}
          </Badge>
        </div>
      </Card>

      {/* Primary KPI Grid (12 required metrics) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6 gap-3">
        <MetricTile label="PM2.5" value={fmtNum(c.pm25, 1)} unit="µg/m³" sub="Fine aerosol" accent="#f87171" icon={<CloudFog className="w-4 h-4" />} />
        <MetricTile label="PM10" value={fmtNum(c.pm10, 1)} unit="µg/m³" sub="Coarse + fine" accent="#fb923c" icon={<CloudFog className="w-4 h-4" />} />
        <MetricTile label="NOx" value={fmtNum(c.nox, 1)} unit="µg/m³" sub="Est. 1.45×NO₂" accent="#a78bfa" icon={<Activity className="w-4 h-4" />} />
        <MetricTile label="O₃" value={fmtNum(c.o3, 1)} unit="µg/m³" sub="Photochemical" accent="#34d399" icon={<Sun className="w-4 h-4" />} />
        <MetricTile label="Temperature" value={fmtNum(c.temperature_c, 1)} unit="°C" sub="2 m surface" accent="#fbbf24" icon={<Thermometer className="w-4 h-4" />} />
        <MetricTile label="Humidity" value={fmtNum(c.relative_humidity_pct, 0)} unit="%" sub="Relative (RH)" accent="#38bdf8" icon={<Droplets className="w-4 h-4" />} />
        <MetricTile label="Wind Speed" value={fmtNum(c.wind_speed_ms, 1)} unit="m/s" sub="10 m level" accent="#22d3ee" icon={<Wind className="w-4 h-4" />} />
        <MetricTile label="Wind Dir" value={c.wind_cardinal || "—"} unit={c.wind_direction_deg != null ? `${Math.round(c.wind_direction_deg)}°` : ""} sub="Origin bearing" accent="#38bdf8" icon={<Compass className="w-4 h-4" />} />
        <MetricTile label="Solar Flux" value={fmtNum(c.solar_radiation_wm2, 0)} unit="W/m²" sub="Shortwave" accent="#fbbf24" icon={<Sun className="w-4 h-4" />} />
        <MetricTile label="PBL Height" value={fmtNum(c.pbl_height_m, 0)} unit="m" sub={c.is_pbl_estimated ? "Estimated" : "NWP model"} accent="#22d3ee" icon={<Layers className="w-4 h-4" />} />
        <MetricTile label="Inversion" value={fmtNum(c.inversion_strength_c_per_100m, 2)} unit="°C/100m" sub="dT/dz (est.)" accent="#f472b6" icon={<Gauge className="w-4 h-4" />} />
        <MetricTile
          label="Coupling ΔPM2.5"
          value={
            ms.coupling_snapshot
              ? `${ms.coupling_snapshot.delta_pm25 >= 0 ? "+" : ""}${ms.coupling_snapshot.delta_pm25.toFixed(1)}`
              : "—"
          }
          unit="µg/m³"
          sub={ms.coupling_snapshot ? `ΔPBL ${ms.coupling_snapshot.delta_pbl_m.toFixed(0)} m` : "Feedback delta"}
          accent="#22d3ee"
          icon={<Layers className="w-4 h-4" />}
        />
      </div>

      {/* 72-Hour Forecast Charts Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle>72-Hour AQI Forecast (with uncertainty band)</CardTitle>
            <Badge variant="cyan">CPCB NAQI</Badge>
          </CardHeader>
          <CardContent>
            <ForecastChart data={data.forecast_72h} metric="aqi" color="#22d3ee" unit="AQI" height={230} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>72-Hour PM2.5 Forecast</CardTitle>
            <Badge variant="red">µg/m³</Badge>
          </CardHeader>
          <CardContent>
            <ForecastChart data={data.forecast_72h} metric="pm25" color="#f87171" unit="µg/m³" height={230} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>72-Hour PM10 Forecast</CardTitle>
            <Badge variant="amber">µg/m³</Badge>
          </CardHeader>
          <CardContent>
            <ForecastChart data={data.forecast_72h} metric="pm10" color="#fb923c" unit="µg/m³" height={210} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>72-Hour O₃ Forecast</CardTitle>
            <Badge variant="green">µg/m³</Badge>
          </CardHeader>
          <CardContent>
            <ForecastChart data={data.forecast_72h} metric="o3" color="#34d399" unit="µg/m³" height={210} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>72-Hour NOx Forecast</CardTitle>
            <Badge variant="slate">µg/m³</Badge>
          </CardHeader>
          <CardContent>
            <ForecastChart data={data.forecast_72h} metric="nox" color="#a78bfa" unit="µg/m³" height={210} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Meteorological Forecast (Temp, Wind, Scaled PBL & Solar)</CardTitle>
            <Badge variant="cyan">Coupled Met</Badge>
          </CardHeader>
          <CardContent>
            {metChartData.length ? (
              <ResponsiveContainer width="100%" height={210}>
                <LineChart data={metChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={42} tickLine={false} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} tickLine={false} width={44} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "rgba(9, 18, 36, 0.96)",
                      border: "1px solid #1e3a5f",
                      borderRadius: "8px",
                      fontSize: "11px",
                    }}
                    formatter={(val: any, name: string, item: any) => {
                      if (name === "PBL (÷25)") return [`${item.payload.pblRaw} m`, "PBL Height"];
                      if (name === "Solar (÷20)") return [`${item.payload.solarRaw} W/m²`, "Solar Flux"];
                      if (name === "Temp (°C)") return [`${val} °C`, name];
                      return [`${val} m/s`, name];
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <Line type="monotone" dataKey="temp" name="Temp (°C)" stroke="#fb923c" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="wind" name="Wind (m/s)" stroke="#38bdf8" dot={false} strokeWidth={1.8} />
                  <Line type="monotone" dataKey="pbl" name="PBL (÷25)" stroke="#22d3ee" dot={false} strokeWidth={1.8} strokeDasharray="4 2" />
                  <Line type="monotone" dataKey="solar" name="Solar (÷20)" stroke="#fbbf24" dot={false} strokeWidth={1.5} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[210px] flex items-center justify-center text-xs text-slate-400">
                No meteorological forecast available.
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
