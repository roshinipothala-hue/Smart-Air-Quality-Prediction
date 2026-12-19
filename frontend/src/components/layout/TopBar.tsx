import React from "react";
import { Menu, Radio, RefreshCw } from "lucide-react";
import type { PageId } from "../../types";
import { Badge, Button } from "../ui/primitives";

const PAGE_TITLES: Record<PageId, { title: string; subtitle: string }> = {
  dashboard: {
    title: "Delhi NCR Atmospheric Command Dashboard",
    subtitle: "Live coupled weather–chemistry state and 72-hour air-quality outlook",
  },
  forecast: {
    title: "72-Hour Coupled Forecast",
    subtitle: "Hourly station-level predictions, uncertainty intervals, and CSV export",
  },
  map: {
    title: "Interactive Delhi NCR GIS Map",
    subtitle: "Monitoring stations, pollutant heatmaps, wind, PBL height, and fire layers",
  },
  coupling: {
    title: "Two-Way Weather–Chemistry Interaction",
    subtitle: "Bidirectional aerosol–radiation–inversion–PBL–photochemistry feedback engine",
  },
  inversion: {
    title: "Temperature Inversion Monitor",
    subtitle: "Vertical thermal structure, stability classification, and accumulation index",
  },
  plume: {
    title: "Stubble-Burning Plume Dispersion",
    subtitle: "Satellite active fire detections and simplified Gaussian-advection plume footprints",
  },
  validation: {
    title: "Model Performance & Validation",
    subtitle: "Chronological hold-out evaluation metrics (no data leakage, no fabricated scores)",
  },
  status: {
    title: "Data Sources & System Status",
    subtitle: "External API health, model versions, database backend, and async pipeline jobs",
  },
};

export const TopBar: React.FC<{
  page: PageId;
  onOpenMenu: () => void;
  wsConnected: boolean;
  onRefresh: () => void;
  refreshing: boolean;
}> = ({ page, onOpenMenu, wsConnected, onRefresh, refreshing }) => {
  const info = PAGE_TITLES[page];
  return (
    <header className="sticky top-0 z-30 h-16 px-4 lg:px-6 border-b border-slate-800/80 bg-navy-950/90 backdrop-blur-md flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onOpenMenu}
          className="lg:hidden p-2 rounded-lg border border-slate-800 text-slate-300 hover:text-white"
          aria-label="Open navigation"
        >
          <Menu className="w-4 h-4" />
        </button>
        <div className="min-w-0">
          <h1 className="text-sm lg:text-base font-bold text-slate-50 truncate">{info.title}</h1>
          <p className="text-[11px] text-slate-400 truncate hidden sm:block">{info.subtitle}</p>
        </div>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
        <Badge variant={wsConnected ? "green" : "amber"} className="hidden sm:inline-flex">
          <Radio className="w-3 h-3" />
          {wsConnected ? "Live WS" : "Polling"}
        </Badge>
        <Button variant="secondary" size="sm" onClick={onRefresh} disabled={refreshing}>
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
          <span className="hidden sm:inline">{refreshing ? "Syncing..." : "Refresh Data"}</span>
        </Button>
      </div>
    </header>
  );
};
