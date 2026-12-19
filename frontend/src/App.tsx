import React, { useEffect, useState } from "react";
import { api } from "./lib/api";
import type { DashboardPayload, PageId } from "./types";
import { Sidebar } from "./components/layout/Sidebar";
import { TopBar } from "./components/layout/TopBar";
import { DashboardPage } from "./pages/DashboardPage";
import { ForecastPage } from "./pages/ForecastPage";
import { GisMapPage } from "./pages/GisMapPage";
import { CouplingPage } from "./pages/CouplingPage";
import { InversionPage } from "./pages/InversionPage";
import { PlumePage } from "./pages/PlumePage";
import { ValidationPage } from "./pages/ValidationPage";
import { SystemStatusPage } from "./pages/SystemStatusPage";

export const App: React.FC = () => {
  const [page, setPage] = useState<PageId>("dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dashboard, setDashboard] = useState<DashboardPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);

  const loadDashboard = async () => {
    try {
      const res = await api.getDashboard("DL_ITO");
      setDashboard(res);
    } catch {
      // Backend might still be starting up
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
    const timer = setInterval(loadDashboard, 60000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const wsUrl = `${protocol}://${window.location.host}/ws/live`;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = () => {
        // Refresh dashboard periodically when live updates arrive
      };
    } catch {
      setWsConnected(false);
    }
    return () => {
      if (ws) ws.close();
    };
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await api.triggerRefresh();
      setTimeout(() => {
        loadDashboard();
        setRefreshing(false);
      }, 3500);
    } catch {
      setRefreshing(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-navy-950 text-slate-100">
      <Sidebar
        active={page}
        onSelect={setPage}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          page={page}
          onOpenMenu={() => setMobileOpen(true)}
          wsConnected={wsConnected}
          onRefresh={handleRefresh}
          refreshing={refreshing}
        />
        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          {page === "dashboard" && <DashboardPage data={dashboard} loading={loading} />}
          {page === "forecast" && <ForecastPage />}
          {page === "map" && <GisMapPage />}
          {page === "coupling" && <CouplingPage />}
          {page === "inversion" && <InversionPage />}
          {page === "plume" && <PlumePage />}
          {page === "validation" && <ValidationPage />}
          {page === "status" && <SystemStatusPage />}
        </main>
        <footer className="px-6 py-3 border-t border-slate-800/70 text-[10px] text-slate-500 flex flex-wrap justify-between gap-2">
          <span>AtmoCouple NCR — Coupled Weather–Chemistry Forecasting System (Delhi NCR)</span>
          <span>Live data: Open-Meteo &amp; CAMS (optional CPCB/NASA FIRMS/WRF-Chem via .env)</span>
        </footer>
      </div>
    </div>
  );
};

export default App;
