import React, { useEffect, useState } from "react";
import { Cpu, Database, Play, RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import type { SystemStatusPayload } from "../types";
import { formatTimeIST } from "../lib/aqi";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, MetricTile } from "../components/ui/primitives";

export const SystemStatusPage: React.FC = () => {
  const [data, setData] = useState<SystemStatusPayload | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    api.getSystemStatus().then(setData).catch(() => {});
  };

  useEffect(() => {
    load();
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, []);

  const runAction = async (label: string, fn: () => Promise<{ job_id: string; message: string }>) => {
    const res = await fn();
    setMsg(`${label}: ${res.message} (Job ${res.job_id})`);
    load();
  };

  return (
    <div className="space-y-5">
      {/* Control Actions */}
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-slate-300">
          Run asynchronous backend pipeline tasks. Progress is tracked under Recent Jobs below.
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={() => runAction("Data Refresh", api.triggerRefresh)}>
            <RefreshCw className="w-3.5 h-3.5" />
            Sync Live Data
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => runAction("72h Forecast", () => api.triggerForecastGenerate(undefined, true))}
          >
            <Play className="w-3.5 h-3.5" />
            Generate 72h Forecast
          </Button>
          <Button size="sm" onClick={() => runAction("ML Training", () => api.triggerTrain(45))}>
            <Cpu className="w-3.5 h-3.5" />
            Train Baseline ML
          </Button>
        </div>
      </Card>

      {msg && (
        <div className="text-xs px-4 py-2 rounded-lg border border-cyan-500/35 bg-cyan-500/10 text-cyan-200">
          {msg}
        </div>
      )}

      {/* System Counts */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <MetricTile
          label="Database Backend"
          value={data?.database.dialect.toUpperCase() || "—"}
          sub={
            data?.database.is_sqlite_fallback
              ? "Local fallback (PostGIS SQL in /db/init.sql)"
              : `PostGIS: ${data?.database.postgis_enabled ? "ON" : "OFF"}`
          }
          accent="#22d3ee"
          icon={<Database className="w-4 h-4" />}
        />
        <MetricTile label="Stations" value={String(data?.counts.stations ?? 0)} sub="Delhi NCR CAAQMS" accent="#34d399" />
        <MetricTile label="Observations" value={String(data?.counts.air_quality_observations ?? 0)} sub="Stored AQ rows" accent="#38bdf8" />
        <MetricTile label="Forecast Rows" value={String(data?.counts.pollutant_forecasts ?? 0)} sub="Coupled 72h outputs" accent="#a78bfa" />
      </div>

      {/* Data Sources Table */}
      <Card>
        <CardHeader>
          <CardTitle>External Data Source Integrations</CardTitle>
          <Badge variant="slate">{data?.data_sources.length || 0} adapters</Badge>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 text-left">Source</th>
                <th className="py-2 text-left">Category</th>
                <th className="py-2 text-left">Status</th>
                <th className="py-2 text-left">Last Update</th>
                <th className="py-2 text-right">Records</th>
                <th className="py-2 text-left pl-4">Error / Config Hint</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(data?.data_sources || []).map((s) => (
                <tr key={s.source_key}>
                  <td className="py-2.5">
                    <div className="font-semibold text-slate-100">{s.display_name}</div>
                    <div className="text-[10px] text-slate-500">{s.attribution}</div>
                  </td>
                  <td className="py-2.5 text-slate-300">{s.category}</td>
                  <td className="py-2.5">
                    <Badge
                      variant={
                        s.status === "connected"
                          ? "green"
                          : s.status === "error"
                          ? "red"
                          : s.status === "pending"
                          ? "cyan"
                          : "amber"
                      }
                    >
                      {s.status}
                    </Badge>
                  </td>
                  <td className="py-2.5 font-mono text-slate-300 whitespace-nowrap">
                    {formatTimeIST(s.last_success_at)}
                  </td>
                  <td className="py-2.5 text-right font-mono">{s.records_fetched}</td>
                  <td className="py-2.5 pl-4 text-slate-400 max-w-xs">
                    {s.error_message || s.config_hint || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {/* Atmospheric & DL Runtime Status */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Atmospheric & Deep-Learning Runtime Checks</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            <div className="rounded-lg bg-navy-950 border border-slate-800 p-3 flex justify-between gap-2">
              <div>
                <div className="font-semibold text-slate-100">WRF-Chem Coupled Model</div>
                <div className="text-slate-400 mt-0.5">{data?.wrf_chem.reason || "Connected"}</div>
              </div>
              <Badge variant={data?.wrf_chem.available ? "green" : "amber"}>{data?.wrf_chem.status}</Badge>
            </div>
            <div className="rounded-lg bg-navy-950 border border-slate-800 p-3 flex justify-between gap-2">
              <div>
                <div className="font-semibold text-slate-100">PyTorch ConvLSTM</div>
                <div className="text-slate-400 mt-0.5">{data?.deep_learning_runtime.convlstm.note}</div>
              </div>
              <Badge variant={data?.deep_learning_runtime.convlstm.pytorch_available ? "green" : "amber"}>
                {data?.deep_learning_runtime.convlstm.pytorch_available ? "Ready" : "Unavailable"}
              </Badge>
            </div>
            <div className="rounded-lg bg-navy-950 border border-slate-800 p-3 flex justify-between gap-2">
              <div>
                <div className="font-semibold text-slate-100">PyTorch Spatial GNN</div>
                <div className="text-slate-400 mt-0.5">{data?.deep_learning_runtime.gnn.note}</div>
              </div>
              <Badge variant={data?.deep_learning_runtime.gnn.pytorch_available ? "green" : "amber"}>
                {data?.deep_learning_runtime.gnn.pytorch_available ? "Ready" : "Unavailable"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Background Jobs</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs max-h-[260px] overflow-y-auto">
            {data?.recent_jobs.length ? (
              data.recent_jobs.map((j) => (
                <div key={j.job_id} className="rounded-lg bg-navy-950 border border-slate-800 p-2.5 flex items-center justify-between gap-2">
                  <div>
                    <div className="font-mono text-slate-200">{j.job_id}</div>
                    <div className="text-[10px] text-slate-400">
                      {j.kind} • started {formatTimeIST(j.started_at)}
                    </div>
                    {j.error && <div className="text-[10px] text-rose-300 mt-0.5">{j.error}</div>}
                  </div>
                  <Badge variant={j.status === "completed" ? "green" : j.status === "failed" ? "red" : "cyan"}>
                    {j.status}
                  </Badge>
                </div>
              ))
            ) : (
              <div className="text-slate-400 text-center py-6">No background jobs triggered yet in this session.</div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
