import React, { useState } from "react";
import type { CouplingResult } from "../../types";

interface NodeDef {
  id: string;
  label: string;
  sub: string;
  x: number;
  y: number;
  color: string;
  group: "chemistry" | "meteorology";
  metric: string;
  explanation: string;
}

export const CouplingDiagram: React.FC<{ data: CouplingResult | null }> = ({ data }) => {
  const [selectedId, setSelectedId] = useState<string>("pm25");

  const d = data?.deltas;
  const c = data?.coupled;
  const u = data?.uncoupled;

  const nodes: NodeDef[] = [
    {
      id: "pm25",
      label: "PM2.5 Aerosols",
      sub: c ? `${c.pm25} µg/m³ (${(d?.delta_pm25_ugm3 ?? 0) >= 0 ? "+" : ""}${d?.delta_pm25_ugm3 ?? 0})` : "—",
      x: 110,
      y: 75,
      color: "#f87171",
      group: "chemistry",
      metric: c ? `Uncoupled ${u?.pm25} → Coupled ${c.pm25} µg/m³ (AOD ~${c.aod_550})` : "—",
      explanation:
        "Fine aerosols scatter and absorb incoming solar radiation (Beer-Lambert attenuation), modulated by relative humidity hygroscopic growth f(RH). High PM2.5 initiates radiative cooling feedback during hazy days.",
    },
    {
      id: "solar",
      label: "Solar Radiation",
      sub: c ? `${c.solar_radiation_wm2} W/m² (${d?.delta_solar_wm2 ?? 0})` : "—",
      x: 340,
      y: 50,
      color: "#fbbf24",
      group: "meteorology",
      metric: c ? `Uncoupled ${u?.solar_radiation_wm2} → Coupled ${c.solar_radiation_wm2} W/m²` : "—",
      explanation:
        "Attenuated by aerosol optical depth (AOD). Lower incoming shortwave flux reduces both surface sensible heat flux and NO₂ photolysis rates (affecting O₃ production).",
    },
    {
      id: "temp",
      label: "Surface Temp",
      sub: c ? `${c.temperature_c} °C (${(d?.delta_surface_temp_c ?? 0) >= 0 ? "+" : ""}${d?.delta_surface_temp_c ?? 0})` : "—",
      x: 575,
      y: 75,
      color: "#fb923c",
      group: "meteorology",
      metric: c ? `ΔT = ${(d?.delta_surface_temp_c ?? 0) >= 0 ? "+" : ""}${d?.delta_surface_temp_c ?? 0} °C` : "—",
      explanation:
        "Daytime dimming cools the surface (negative ΔT, stronger under low wind). At night with zero solar flux, extreme aerosols can exert a small positive longwave blanketing effect — feedback sign is NOT constant across all conditions.",
    },
    {
      id: "inv",
      label: "Inversion Strength",
      sub: c ? `${c.inversion_strength_c_per_100m} °C/100m` : "—",
      x: 575,
      y: 215,
      color: "#a78bfa",
      group: "meteorology",
      metric: c ? `Δ(dT/dz) = ${(d?.delta_inversion_strength ?? 0) >= 0 ? "+" : ""}${d?.delta_inversion_strength ?? 0}` : "—",
      explanation:
        "Surface cooling strengthens positive near-surface lapse rates (dT/dz > 0), increasing static stability and suppressing vertical turbulent eddies.",
    },
    {
      id: "pbl",
      label: "PBL Height",
      sub: c ? `${c.pbl_height_m} m (${d?.delta_pbl_height_m ?? 0} m)` : "—",
      x: 340,
      y: 245,
      color: "#22d3ee",
      group: "meteorology",
      metric: c ? `Uncoupled ${u?.pbl_height_m} → Coupled ${c.pbl_height_m} m` : "—",
      explanation:
        "Lower buoyancy flux and stronger capping inversions compress the Planetary Boundary Layer height, shrinking the air volume available for vertical pollutant dispersion.",
    },
    {
      id: "o3",
      label: "O₃ & NOx Chemistry",
      sub: c ? `O₃ ${c.o3} | NOx ${c.nox}` : "—",
      x: 110,
      y: 215,
      color: "#34d399",
      group: "chemistry",
      metric: c ? `ΔO₃ = ${(d?.delta_o3_ugm3 ?? 0) >= 0 ? "+" : ""}${d?.delta_o3_ugm3 ?? 0} µg/m³` : "—",
      explanation:
        "Surface ozone depends nonlinearly on solar radiation, temperature-dependent kinetics, and NOx titration. Trapped NOx under low PBL can suppress O₃ locally near urban corridors.",
    },
  ];

  const selected = nodes.find((n) => n.id === selectedId) || nodes[0];

  return (
    <div className="space-y-4">
      <div className="relative rounded-xl border border-slate-800 bg-navy-950/90 p-3 overflow-x-auto">
        <svg viewBox="0 0 690 305" className="w-full min-w-[580px] h-auto">
          <defs>
            <marker id="arrowCyan" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#22d3ee" />
            </marker>
            <marker id="arrowOrange" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#fb923c" />
            </marker>
            <marker id="arrowGreen" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#34d399" />
            </marker>
          </defs>

          {/* Loop background label */}
          <text x="345" y="154" textAnchor="middle" fill="#64748b" fontSize="11" fontWeight="600">
            TWO-WAY FEEDBACK LOOP
          </text>
          <text x="345" y="170" textAnchor="middle" fill="#22d3ee" fontSize="10" fontFamily="monospace">
            {data ? `gain = ${data.deltas.feedback_gain >= 0 ? "+" : ""}${data.deltas.feedback_gain} (${data.iterations} iter)` : "loading..."}
          </text>

          {/* Arrows */}
          <path d="M 182 68 Q 225 52 266 52" fill="none" stroke="#fb923c" strokeWidth="2.2" markerEnd="url(#arrowOrange)" opacity="0.85" />
          <path d="M 412 52 Q 460 52 500 68" fill="none" stroke="#fb923c" strokeWidth="2.2" markerEnd="url(#arrowOrange)" opacity="0.85" />
          <path d="M 575 107 L 575 180" fill="none" stroke="#fb923c" strokeWidth="2.2" markerEnd="url(#arrowOrange)" opacity="0.85" />
          <path d="M 505 224 Q 460 242 414 244" fill="none" stroke="#22d3ee" strokeWidth="2.2" markerEnd="url(#arrowCyan)" opacity="0.85" />
          <path d="M 268 232 Q 185 185 135 110" fill="none" stroke="#22d3ee" strokeWidth="2.4" strokeDasharray="5 3" markerEnd="url(#arrowCyan)" opacity="0.9" />
          <path d="M 266 244 Q 225 240 184 224" fill="none" stroke="#34d399" strokeWidth="2" markerEnd="url(#arrowGreen)" opacity="0.85" />
          <path d="M 315 80 Q 220 140 140 184" fill="none" stroke="#34d399" strokeWidth="1.6" strokeDasharray="4 4" markerEnd="url(#arrowGreen)" opacity="0.7" />

          {/* Arrow Labels */}
          <text x="224" y="42" textAnchor="middle" fill="#fdba74" fontSize="9">AOD dimming</text>
          <text x="458" y="42" textAnchor="middle" fill="#fdba74" fontSize="9">radiative ΔT</text>
          <text x="612" y="148" textAnchor="middle" fill="#fdba74" fontSize="9">stability</text>
          <text x="462" y="256" textAnchor="middle" fill="#67e8f9" fontSize="9">caps mixing</text>
          <text x="225" y="160" textAnchor="middle" fill="#67e8f9" fontSize="9">trapping</text>
          <text x="226" y="256" textAnchor="middle" fill="#6ee7b7" fontSize="9">titration/dilution</text>

          {/* Nodes */}
          {nodes.map((node) => {
            const isSel = selectedId === node.id;
            return (
              <g
                key={node.id}
                onClick={() => setSelectedId(node.id)}
                className="cursor-pointer"
                style={{ transition: "transform 0.15s ease" }}
              >
                <rect
                  x={node.x - 74}
                  y={node.y - 30}
                  width="148"
                  height="60"
                  rx="10"
                  fill={isSel ? "#11223f" : "#0b162b"}
                  stroke={isSel ? node.color : "#334155"}
                  strokeWidth={isSel ? 2.4 : 1.2}
                />
                <circle cx={node.x - 58} cy={node.y - 10} r="4" fill={node.color} />
                <text
                  x={node.x - 48}
                  y={node.y - 6}
                  fill="#f1f5f9"
                  fontSize="11.5"
                  fontWeight="700"
                >
                  {node.label}
                </text>
                <text
                  x={node.x - 58}
                  y={node.y + 15}
                  fill={node.color}
                  fontSize="10.5"
                  fontFamily="monospace"
                >
                  {node.sub}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Selected node explanation */}
      <div className="rounded-xl border border-slate-800 bg-navy-900/70 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full" style={{ background: selected.color }} />
            <span className="text-sm font-semibold text-slate-100">{selected.label}</span>
            <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">
              {selected.group}
            </span>
          </div>
          <p className="mt-1.5 text-xs text-slate-300 leading-relaxed max-w-3xl">
            {selected.explanation}
          </p>
        </div>
        <div className="shrink-0 font-mono text-xs text-cyan-300 bg-navy-950 border border-slate-800 rounded-lg px-3 py-2">
          {selected.metric}
        </div>
      </div>
    </div>
  );
};
