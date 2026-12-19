import React, { useEffect, useState } from "react";
import { Play } from "lucide-react";
import {
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
} from "recharts";
import { api } from "../lib/api";
import type { ValidationPayload } from "../types";
import { fmtNum, formatTimeIST } from "../lib/aqi";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, EmptyNotice } from "../components/ui/primitives";

const TARGETS = ["PM25", "PM10", "NOX", "O3", "AQI"];

export const ValidationPage: React.FC = () => {
  const [data, setData] = useState<ValidationPayload | null>(null);
  const [target, setTarget] = useState("PM25");
  const [regime, setRegime] = useState("all");
  const [trainingMsg, setTrainingMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    api.getValidation().then(setData).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const handleTrain = async () => {
    setBusy(true);
    setTrainingMsg("Starting chronological training on real historical Open-Meteo Archive + CAMS data...");
    try {
      const res = await api.triggerTrain(45);
      // Poll job status briefly until completed or failed
      const poll = async () => {
        for (let i = 0; i < 40; i++) {
          await new Promise((r) => setTimeout(r, 2000));
          const job = await api.getJob(res.job_id);
          if (job.status === "completed") {
            setTrainingMsg("Training & evaluation completed! Showing real hold-out metrics.");
            load();
            setBusy(false);
            return;
          }
          if (job.status === "failed") {
            setTrainingMsg(`Training failed: ${job.error || "Unknown error"}`);
            setBusy(false);
            return;
          }
        }
        setTrainingMsg("Job still running in background. Check System Status.");
        setBusy(false);
      };
      poll();
    } catch (e: any) {
      setTrainingMsg(`Error: ${e.message}`);
      setBusy(false);
    }
  };

  const filteredMetrics = (data?.metrics || []).filter(
    (m) => m.target === target && m.regime === regime
  );
  const scatter = (data?.scatter_samples?.[target] || []).slice(0, 60);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <EmptyNotice
          title="Strict Chronological Validation (Zero Data Leakage)"
          body={
            data?.disclaimer ||
            "No validation metrics are fabricated. Click Train / Evaluate Model to fetch historical data and compute genuine MAE, RMSE, MBE, R², and skill vs persistence."
          }
        />
        <Button onClick={handleTrain} disabled={busy} className="shrink-0">
          <Play className="w-3.5 h-3.5" />
          {busy ? "Training..." : "Train & Evaluate Model"}
        </Button>
      </div>

      {trainingMsg && (
        <div className="text-xs px-4 py-2.5 rounded-lg border border-cyan-500/35 bg-cyan-500/10 text-cyan-200">
          {trainingMsg}
        </div>
      )}

      {/* Active model summary */}
      {data?.active_model && (
        <Card className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div>
            <div className="font-semibold text-slate-100">
              {data.active_model.model_name} <span className="font-mono text-cyan-300">({data.active_model.version})</span>
            </div>
            <div className="text-slate-400 mt-0.5">{data.active_model.notes}</div>
          </div>
          <div className="flex flex-wrap gap-2 font-mono">
            <Badge variant="green">Train: {data.active_model.train_samples}</Badge>
            <Badge variant="amber">Val: {data.active_model.val_samples}</Badge>
            <Badge variant="cyan">Test: {data.active_model.test_samples}</Badge>
            <Badge variant="slate">{formatTimeIST(data.active_model.trained_at)}</Badge>
          </div>
        </Card>
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex rounded-lg border border-slate-700 bg-navy-900 p-0.5">
          {TARGETS.map((t) => (
            <button
              key={t}
              onClick={() => setTarget(t)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium ${
                target === t
                  ? "bg-cyan-500/20 text-cyan-200 border border-cyan-500/40"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <select
          value={regime}
          onChange={(e) => setRegime(e.target.value)}
          className="bg-navy-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-100"
        >
          <option value="all">All Weather Conditions</option>
          <option value="inversion_episode">Inversion Episodes (dT/dz &gt; 0.25)</option>
          <option value="normal_weather">Normal Dispersion Conditions</option>
        </select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Actual vs Predicted Scatter */}
        <Card>
          <CardHeader>
            <CardTitle>Actual vs. Predicted ({target}, 24h Hold-Out Test)</CardTitle>
            <Badge variant="cyan">{scatter.length} pts</Badge>
          </CardHeader>
          <CardContent>
            {scatter.length ? (
              <ResponsiveContainer width="100%" height={280}>
                <ScatterChart margin={{ top: 10, right: 16, left: -10, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis type="number" dataKey="actual" name="Actual" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                  <YAxis type="number" dataKey="predicted" name="Predicted" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "rgba(9,18,36,0.96)", border: "1px solid #1e3a5f", borderRadius: 8, fontSize: 11 }}
                    formatter={(val: any, name: string) => [fmtNum(val, 2), name]}
                  />
                  <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 400, y: 400 }]} stroke="#475569" strokeDasharray="4 4" />
                  <Scatter name="Test Samples" data={scatter} fill="#22d3ee" fillOpacity={0.75} />
                </ScatterChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[280px] flex items-center justify-center text-xs text-slate-400">
                No evaluated model yet. Run "Train & Evaluate Model" to populate genuine hold-out scatter plots.
              </div>
            )}
          </CardContent>
        </Card>

        {/* Horizon Comparison Table */}
        <Card>
          <CardHeader>
            <CardTitle>Metrics by Forecast Horizon ({target} • {regime})</CardTitle>
            <Badge variant="slate">24h / 48h / 72h</Badge>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 text-left">Horizon</th>
                  <th className="py-2 text-right">MAE</th>
                  <th className="py-2 text-right">RMSE</th>
                  <th className="py-2 text-right">MBE</th>
                  <th className="py-2 text-right">R²</th>
                  <th className="py-2 text-right">Skill vs Pers</th>
                  <th className="py-2 text-right">n</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {filteredMetrics.length ? (
                  filteredMetrics.map((m) => (
                    <tr key={`${m.target}-${m.horizon_hours}-${m.regime}`}>
                      <td className="py-2 text-cyan-300">{m.horizon_hours}h</td>
                      <td className="py-2 text-right">{fmtNum(m.mae, 2)}</td>
                      <td className="py-2 text-right text-amber-300">{fmtNum(m.rmse, 2)}</td>
                      <td className="py-2 text-right">{fmtNum(m.mbe, 2)}</td>
                      <td className="py-2 text-right text-emerald-300">{fmtNum(m.r2, 3)}</td>
                      <td className="py-2 text-right">{m.skill_vs_persistence != null ? `${(m.skill_vs_persistence * 100).toFixed(1)}%` : "—"}</td>
                      <td className="py-2 text-right text-slate-400">{m.sample_count}</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-slate-400">
                      No evaluated rows for this target/regime yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>

      {/* Model Registry */}
      <Card>
        <CardHeader>
          <CardTitle>Model Registry (Honest Runtime & Training Status)</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 text-left">Architecture</th>
                <th className="py-2 text-left">Version</th>
                <th className="py-2 text-left">Status</th>
                <th className="py-2 text-left">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(data?.model_registry || []).map((v) => (
                <tr key={`${v.model_name}-${v.version}`}>
                  <td className="py-2 font-medium text-slate-200">{v.model_name}</td>
                  <td className="py-2 font-mono text-slate-400">{v.version}</td>
                  <td className="py-2">
                    <Badge variant={v.status === "trained" ? "green" : v.status.includes("unavailable") ? "amber" : "slate"}>
                      {v.status}
                    </Badge>
                  </td>
                  <td className="py-2 text-slate-400">{v.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
};
