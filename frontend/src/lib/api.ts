import type {
  CouplingResult,
  DashboardPayload,
  Forecast72hPayload,
  GisPayload,
  InversionCurrent,
  PlumePayload,
  Station,
  SystemStatusPayload,
  ValidationPayload,
} from "../types";

const BASE = "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getDashboard: (stationCode?: string) =>
    request<DashboardPayload>(
      `/api/dashboard${stationCode ? `?station_code=${encodeURIComponent(stationCode)}` : ""}`
    ),
  getStations: () => request<{ count: number; stations: Station[] }>("/api/stations"),
  getForecast72h: (stationCode: string) =>
    request<Forecast72hPayload>(`/api/forecast/72h?station_code=${encodeURIComponent(stationCode)}`),
  getGisAirQuality: () => request<GisPayload>("/api/gis/air-quality"),
  getCouplingCurrent: (stationCode?: string) =>
    request<{
      station: { station_code: string; name: string; city: string };
      observed_at: string | null;
      source: string;
      current_coupling: CouplingResult;
      forecast_coupling_series: Array<{
        valid_at: string;
        delta_solar_wm2: number;
        delta_surface_temp_c: number;
        delta_inversion_strength: number;
        delta_pbl_height_m: number;
        delta_pm25_ugm3: number;
        delta_o3_ugm3: number;
        feedback_gain: number;
        iterations: number;
      }>;
    }>(`/api/coupling/current${stationCode ? `?station_code=${encodeURIComponent(stationCode)}` : ""}`),
  simulateCoupling: (payload: Record<string, number>) =>
    request<CouplingResult>("/api/coupling/simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getInversionCurrent: (params?: {
    city?: string;
    weak?: number;
    moderate?: number;
    strong?: number;
  }) => {
    const q = new URLSearchParams();
    if (params?.city) q.set("city", params.city);
    if (params?.weak !== undefined) q.set("weak_threshold", String(params.weak));
    if (params?.moderate !== undefined) q.set("moderate_threshold", String(params.moderate));
    if (params?.strong !== undefined) q.set("strong_threshold", String(params.strong));
    return request<InversionCurrent>(`/api/inversion/current?${q.toString()}`);
  },
  getInversionHistory: (city = "Delhi") =>
    request<{
      city: string;
      count: number;
      history: Array<{
        observed_at: string;
        surface_temp_c: number;
        inversion_strength_c_per_100m: number;
        inversion_top_m: number;
        pbl_height_m: number;
        classification: string;
        stability_class: string;
        accumulation_index: number;
        wind_speed_ms: number;
        is_estimated: boolean;
      }>;
    }>(`/api/inversion/history?city=${encodeURIComponent(city)}`),
  getFires: () =>
    request<{
      status: string;
      configured: boolean;
      count: number;
      error: string | null;
      config_hint: string;
      fires: Array<{
        id: number;
        latitude: number;
        longitude: number;
        frp_mw: number;
        brightness: number;
        confidence: string;
        acq_datetime: string;
        satellite: string;
        distance_to_delhi_km: number;
        state_region: string;
      }>;
    }>("/api/satellite/fires"),
  getPlumes: () => request<PlumePayload>("/api/dispersion/plume"),
  getValidation: () => request<ValidationPayload>("/api/validation/metrics"),
  getSystemStatus: () => request<SystemStatusPayload>("/api/model/status"),
  triggerTrain: (historyDays = 45) =>
    request<{ job_id: string; status: string; message: string }>("/api/model/train", {
      method: "POST",
      body: JSON.stringify({ history_days: historyDays }),
    }),
  triggerForecastGenerate: (stationCode?: string, enableCoupling = true) =>
    request<{ job_id: string; status: string; message: string }>("/api/forecast/generate", {
      method: "POST",
      body: JSON.stringify({ station_code: stationCode || null, enable_coupling: enableCoupling }),
    }),
  triggerRefresh: () =>
    request<{ job_id: string; status: string; message: string }>("/api/data/refresh", {
      method: "POST",
    }),
  getJob: (jobId: string) =>
    request<{ job_id: string; status: string; result?: any; error?: string }>(`/api/jobs/${jobId}`),
};
