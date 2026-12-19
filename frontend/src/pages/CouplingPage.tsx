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
import type { CouplingResult } from "../types";
import { formatShortHourIST } from "../lib/aqi";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, EmptyNotice } from "../components/ui/primitives";
import { CouplingDiagram } from "../components/charts/CouplingDiagram";

export const CouplingPage: React.FC = () => {
  const [coupling, setCoupling] = useState<CouplingResult | null>(null);
  const [series, setSeries] = useState<any[]>([]);
  const [simState, setSimState] = useState({
    pm25: 220,
    solar_radiation_wm2: 380,
    temperature_c: 15,
    relative_humidity_pct: 78,
    wind_speed_ms: 1.3,
    pbl_height_m: 340,
    inversion_strength_c_per_100m: 0.45,
    precipitation_mm: 0,
  });
  const [simResult, setSimResult] = useState<CouplingResult | null>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    api.getCouplingCurrent("DL_ITO").then((res) => {
      setCoupling(res.current_coupling);
      setSeries(
        res.forecast_coupling_series.map((s) => ({
          label: formatShortHourIST(s.valid_at),
          delta_pm25: s.delta_pm25_ugm3,
          delta_pbl: s.delta_pbl_height_m,
          delta_solar: s.delta_solar_wm2,
          delta_temp: s.delta_surface_temp_c,
        }))
      );
    });
  }, []);

  const handleSimulate = async () => {
    setRunning(true);
    try {
      const res = await api.simulateCoupling({
        ...simState,
        pm10: Math.round(simState.pm25 * 1.65),
        nox: Math.round(25 + simState.pm25 * 0.25),
        o3: 38,
        cloud_cover_pct: 10,
      });
      setSimResult(res);
    } finally {
      setRunning(false);
    }
  };

  const activeDiagramData = simResult || coupling;

  return (
    <div className="space-y-5">
      <EmptyNotice
        title="Scientific Transparency: Physics-Guided Coupled Approximation"
        body="This engine iteratively couples aerosol radiative attenuation, surface temperature response (daytime cooling vs. slight nighttime blanketing), inversion stability, PBL suppression, and photochemistry. It is explicitly labeled as a physics-guided parameterization rather than an executed 3D WRF-Chem simulation."
      />

      {/* Interactive Scientific Process Diagram */}
      <Card>
        <CardHeader>
          <CardTitle>Interactive Two-Way Weather–Chemistry Feedback Diagram (click any node)</CardTitle>
          <Badge variant={simResult ? "amber" : "cyan"}>
            {simResult ? "Interactive Scenario" : "Current Modeled State"}
          </Badge>
        </CardHeader>
        <CardContent>
          <CouplingDiagram data={activeDiagramData} />
        </CardContent>
      </Card>

      {/* Interactive What-If Simulator */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Interactive Atmospheric Scenario Simulator</CardTitle>
            <Button size="sm" onClick={handleSimulate} disabled={running}>
              {running ? "Iterating..." : "Run Coupled Iteration"}
            </Button>
          </CardHeader>
          <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            {[
              { key: "pm25", label: "Baseline PM2.5 (µg/m³)", min: 20, max: 500, step: 10 },
              { key: "solar_radiation_wm2", label: "Solar Radiation (W/m²)", min: 0, max: 850, step: 20 },
              { key: "wind_speed_ms", label: "Wind Speed (m/s)", min: 0.4, max: 10, step: 0.2 },
              { key: "relative_humidity_pct", label: "Relative Humidity (%)", min: 20, max: 98, step: 2 },
              { key: "pbl_height_m", label: "Uncoupled PBL Height (m)", min: 120, max: 2000, step: 20 },
              { key: "inversion_strength_c_per_100m", label: "Inversion (dT/dz °C/100m)", min: -0.6, max: 1.5, step: 0.05 },
              { key: "temperature_c", label: "Surface Temp (°C)", min: 4, max: 42, step: 1 },
              { key: "precipitation_mm", label: "Precipitation (mm/h)", min: 0, max: 15, step: 0.5 },
            ].map((ctrl) => (
              <div key={ctrl.key} className="bg-navy-950/80 border border-slate-800 rounded-lg p-2.5">
                <div className="flex justify-between mb-1">
                  <span className="text-slate-300">{ctrl.label}</span>
                  <span className="font-mono text-cyan-300">{simState[ctrl.key as keyof typeof simState]}</span>
                </div>
                <input
                  type="range"
                  min={ctrl.min}
                  max={ctrl.max}
                  step={ctrl.step}
                  value={simState[ctrl.key as keyof typeof simState]}
                  onChange={(e) =>
                    setSimState((prev) => ({ ...prev, [ctrl.key]: parseFloat(e.target.value) }))
                  }
                  className="w-full accent-cyan-400"
                />
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Iteration Convergence Table */}
        <Card>
          <CardHeader>
            <CardTitle>Iterative Solver Convergence Trace</CardTitle>
            <Badge variant={activeDiagramData?.converged ? "green" : "amber"}>
              {activeDiagramData?.converged ? "Converged" : `${activeDiagramData?.iterations || 0} iterations`}
            </Badge>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-1.5 text-left">Iter</th>
                  <th className="py-1.5 text-right">PM2.5</th>
                  <th className="py-1.5 text-right">PBL (m)</th>
                  <th className="py-1.5 text-right">Solar</th>
                  <th className="py-1.5 text-right">Temp °C</th>
                  <th className="py-1.5 text-right">|ΔPM2.5|</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(activeDiagramData?.trace || []).map((t) => (
                  <tr key={t.iteration}>
                    <td className="py-1.5 text-cyan-300">#{t.iteration}</td>
                    <td className="py-1.5 text-right text-rose-300">{t.pm25.toFixed(1)}</td>
                    <td className="py-1.5 text-right text-cyan-200">{t.pbl_m.toFixed(0)}</td>
                    <td className="py-1.5 text-right text-amber-300">{t.solar_wm2.toFixed(0)}</td>
                    <td className="py-1.5 text-right text-orange-300">{t.temp_c.toFixed(2)}</td>
                    <td className="py-1.5 text-right text-slate-400">{t.delta_pm25_iter.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            {activeDiagramData?.deltas && (
              <div className="mt-4 grid grid-cols-3 gap-2 text-center font-mono text-[11px]">
                <div className="bg-navy-950 p-2 rounded-lg border border-slate-800">
                  <div className="text-slate-400">ΔSolar</div>
                  <div className="font-bold text-amber-300">{activeDiagramData.deltas.delta_solar_wm2} W/m²</div>
                </div>
                <div className="bg-navy-950 p-2 rounded-lg border border-slate-800">
                  <div className="text-slate-400">ΔPBL Height</div>
                  <div className="font-bold text-cyan-300">{activeDiagramData.deltas.delta_pbl_height_m} m</div>
                </div>
                <div className="bg-navy-950 p-2 rounded-lg border border-slate-800">
                  <div className="text-slate-400">ΔPM2.5</div>
                  <div className="font-bold text-rose-300">
                    {activeDiagramData.deltas.delta_pm25_ugm3 >= 0 ? "+" : ""}
                    {activeDiagramData.deltas.delta_pm25_ugm3} µg/m³
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Feedback Time-Series */}
      <Card>
        <CardHeader>
          <CardTitle>72-Hour Modeled Coupling Adjustments (ΔPM2.5 & ΔPBL Height)</CardTitle>
          <Badge variant="cyan">Forecast Run</Badge>
        </CardHeader>
        <CardContent>
          {series.length ? (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={series} margin={{ top: 8, right: 12, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={40} tickLine={false} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: "rgba(9,18,36,0.96)", border: "1px solid #1e3a5f", borderRadius: 8, fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="delta_pm25" name="ΔPM2.5 (µg/m³)" stroke="#f87171" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="delta_pbl" name="ΔPBL (m)" stroke="#22d3ee" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="delta_solar" name="ΔSolar (W/m²)" stroke="#fbbf24" strokeWidth={1.6} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-xs text-slate-400">
              No forecast coupling diagnostics persisted yet.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
