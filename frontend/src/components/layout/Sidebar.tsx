import React from "react";
import {
  Activity,
  BarChart3,
  CalendarClock,
  Flame,
  Gauge,
  Layers,
  Map as MapIcon,
  ServerCog,
  Wind,
  X,
} from "lucide-react";
import type { PageId } from "../../types";
import { cn } from "../../lib/utils";

const NAV_ITEMS: Array<{ id: PageId; label: string; short: string; icon: React.ReactNode }> = [
  { id: "dashboard", label: "Main Dashboard", short: "Live overview", icon: <Gauge className="w-4 h-4" /> },
  { id: "forecast", label: "72-Hour Forecast", short: "Hourly & CSV", icon: <CalendarClock className="w-4 h-4" /> },
  { id: "map", label: "Interactive GIS Map", short: "Delhi NCR layers", icon: <MapIcon className="w-4 h-4" /> },
  { id: "coupling", label: "Weather–Chemistry", short: "2-way feedback", icon: <Layers className="w-4 h-4" /> },
  { id: "inversion", label: "Inversion Monitor", short: "Vertical profile", icon: <Activity className="w-4 h-4" /> },
  { id: "plume", label: "Plume Dispersion", short: "VIIRS fires", icon: <Flame className="w-4 h-4" /> },
  { id: "validation", label: "Model Performance", short: "Chronological eval", icon: <BarChart3 className="w-4 h-4" /> },
  { id: "status", label: "Data & System Status", short: "Sources & jobs", icon: <ServerCog className="w-4 h-4" /> },
];

export const Sidebar: React.FC<{
  active: PageId;
  onSelect: (id: PageId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}> = ({ active, onSelect, mobileOpen, onCloseMobile }) => {
  const navContent = (
    <div className="flex flex-col h-full bg-navy-900 border-r border-slate-800/90 w-64">
      <div className="px-4 py-4 border-b border-slate-800/80 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-400 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
            <Wind className="w-5 h-5 text-slate-950" />
          </div>
          <div>
            <div className="text-sm font-bold text-slate-50 leading-tight">AtmoCouple NCR</div>
            <div className="text-[10px] text-cyan-300 font-medium tracking-wider uppercase">
              Weather–Chemistry AI
            </div>
          </div>
        </div>
        <button
          onClick={onCloseMobile}
          className="lg:hidden p-1 rounded text-slate-400 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto py-3 px-2.5 space-y-1">
        {NAV_ITEMS.map((item) => {
          const isActive = active === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onSelect(item.id);
                onCloseMobile();
              }}
              className={cn(
                "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-all",
                isActive
                  ? "bg-cyan-500/15 text-cyan-200 border border-cyan-500/35 shadow-sm shadow-cyan-500/10"
                  : "text-slate-300 border border-transparent hover:bg-navy-800 hover:text-slate-100"
              )}
            >
              <span className={isActive ? "text-cyan-300" : "text-slate-400"}>{item.icon}</span>
              <div className="min-w-0">
                <div className="text-xs font-semibold truncate">{item.label}</div>
                <div className="text-[10px] text-slate-400 truncate">{item.short}</div>
              </div>
            </button>
          );
        })}
      </nav>

      <div className="p-3 border-t border-slate-800/80 text-[10px] text-slate-400 space-y-1">
        <div className="flex items-center justify-between">
          <span>Domain</span>
          <span className="text-slate-200 font-mono">Delhi NCR</span>
        </div>
        <div className="flex items-center justify-between">
          <span>Horizon</span>
          <span className="text-slate-200 font-mono">72 h hourly</span>
        </div>
        <div className="flex items-center justify-between">
          <span>Timezone</span>
          <span className="text-slate-200 font-mono">IST (UTC+5:30)</span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:block shrink-0">{navContent}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/70" onClick={onCloseMobile} />
          <div className="relative z-10">{navContent}</div>
        </div>
      )}
    </>
  );
};
