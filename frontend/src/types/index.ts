export type PageId =
  | "dashboard"
  | "forecast"
  | "map"
  | "coupling"
  | "inversion"
  | "plume"
  | "validation"
  | "status";

export interface Station {
  id: number;
  station_code: string;
  name: string;
  city: string;
  state: string;
  agency: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  station_type: string;
  is_active: boolean;
  latest_observation?: {
    observed_at: string;
    aqi: number | null;
    aqi_category: string;
    pm25: number | null;
    pm10: number | null;
    nox: number | null;
    o3: number | null;
    source: string;
  } | null;
}

export interface ForecastPoint {
  horizon_hour: number;
  valid_at: string;
  pm25: number | null;
  pm25_lower: number | null;
  pm25_upper: number | null;
  pm10: number | null;
  pm10_lower: number | null;
  pm10_upper: number | null;
  nox: number | null;
  nox_lower: number | null;
  nox_upper: number | null;
  o3: number | null;
  o3_lower: number | null;
  o3_upper: number | null;
  aqi: number | null;
  aqi_lower: number | null;
  aqi_upper: number | null;
  aqi_category: string;
  temperature_c: number | null;
  humidity_pct: number | null;
  wind_speed_ms: number | null;
  wind_direction_deg: number | null;
  solar_radiation_wm2: number | null;
  pbl_height_m: number | null;
  inversion_strength_c_per_100m: number | null;
  coupling_delta_pm25?: number;
  coupling_delta_pbl_m?: number;
  coupling_delta_solar_wm2?: number;
  coupling_delta_temp_c?: number;
}

export interface DashboardPayload {
  station: {
    station_code: string;
    name: string;
    city: string;
    agency: string;
    latitude: number;
    longitude: number;
  };
  current: {
    aqi: number | null;
    aqi_category: string;
    dominant_pollutant: string | null;
    pm25: number | null;
    pm10: number | null;
    nox: number | null;
    no2: number | null;
    o3: number | null;
    aod_550: number | null;
    temperature_c: number | null;
    relative_humidity_pct: number | null;
    wind_speed_ms: number | null;
    wind_direction_deg: number | null;
    wind_cardinal: string;
    solar_radiation_wm2: number | null;
    pbl_height_m: number | null;
    inversion_strength_c_per_100m: number | null;
    inversion_classification: string;
    stability_class: string;
    data_source: string;
    weather_source: string;
    is_pbl_estimated: boolean;
  };
  timestamps: {
    last_data_update: string | null;
    last_weather_update: string | null;
    forecast_generated_at: string | null;
    server_time_utc: string;
  };
  model_status: {
    active_model: string;
    model_version: string;
    coupling_mode: string;
    run_id: string | null;
    ml_trained: boolean;
    connected_sources: number;
    total_sources: number;
    data_quality: string;
    coupling_snapshot: {
      delta_pm25: number;
      delta_pbl_m: number;
      delta_solar_wm2: number;
      delta_temp_c: number;
      feedback_gain: number;
    } | null;
  };
  forecast_72h: ForecastPoint[];
  recent_observations: Array<{
    observed_at: string;
    pm25: number | null;
    pm10: number | null;
    nox: number | null;
    o3: number | null;
    aqi: number | null;
    source: string;
  }>;
}

export interface Forecast72hPayload {
  station: {
    station_code: string;
    name: string;
    city: string;
    agency: string;
    latitude: number;
    longitude: number;
  };
  run_id: string | null;
  issued_at?: string;
  model_name?: string;
  model_version?: string;
  coupling_mode?: string;
  segments: {
    h0_24: Record<string, number>;
    h24_48: Record<string, number>;
    h48_72: Record<string, number>;
  };
  observed_comparison: Array<{
    observed_at: string;
    pm25: number | null;
    pm10: number | null;
    nox: number | null;
    o3: number | null;
    aqi: number | null;
    source: string;
  }>;
  hourly: ForecastPoint[];
}

export interface GisStation {
  station_code: string;
  name: string;
  city: string;
  state: string;
  agency: string;
  latitude: number;
  longitude: number;
  station_type: string;
  observed_at: string | null;
  aqi: number | null;
  aqi_category: string;
  pm25: number | null;
  pm10: number | null;
  nox: number | null;
  o3: number | null;
  aod_550: number | null;
  temperature_c: number | null;
  humidity_pct: number | null;
  wind_speed_ms: number | null;
  wind_direction_deg: number | null;
  pbl_height_m: number | null;
  inversion_strength_c_per_100m: number | null;
  source: string;
}

export interface GisPayload {
  center: [number, number];
  cities_covered: string[];
  station_count: number;
  stations: GisStation[];
  fires: Array<{
    latitude: number;
    longitude: number;
    frp_mw: number;
    acq_datetime: string;
    state_region: string;
    confidence: string;
  }>;
}

export interface CouplingResult {
  coupling_mode: string;
  converged: boolean;
  iterations: number;
  trace: Array<{
    iteration: number;
    pm25: number;
    pbl_m: number;
    solar_wm2: number;
    temp_c: number;
    inversion_c_per_100m: number;
    delta_pm25_iter: number;
  }>;
  uncoupled: Record<string, number>;
  coupled: Record<string, any>;
  deltas: {
    delta_solar_wm2: number;
    delta_surface_temp_c: number;
    delta_inversion_strength: number;
    delta_pbl_height_m: number;
    delta_pm25_ugm3: number;
    delta_o3_ugm3: number;
    feedback_gain: number;
  };
  assumptions: Record<string, string>;
}

export interface InversionCurrent {
  station: { station_code: string; name: string; city: string };
  observed_at: string;
  surface_temp_c: number | null;
  inversion_top_temp_c: number | null;
  inversion_base_m: number | null;
  inversion_top_m: number | null;
  inversion_strength_c_per_100m: number | null;
  pbl_height_m: number | null;
  classification: string;
  stability_class: string | null;
  richardson_bulk: number | null;
  wind_speed_ms: number | null;
  wind_direction_deg: number | null;
  accumulation_index: number | null;
  profile: Array<{
    height_m: number;
    pressure_hpa: number;
    temp_c: number;
    data_type: string;
  }>;
  source: string;
  is_estimated: boolean;
  thresholds: {
    weak_c_per_100m: number;
    moderate_c_per_100m: number;
    strong_c_per_100m: number;
    documentation: string;
  };
  measurement_note: string;
}

export interface PlumePayload {
  generated_at: string;
  model_type: string;
  disclaimer: string;
  firms_configured: boolean;
  wind_source: string;
  meteorology: {
    wind_speed_ms: number;
    wind_direction_from_deg: number;
    transport_to_deg: number;
    pbl_height_m: number;
    travel_distance_24h_km: number;
  };
  fire_count_total: number;
  fire_count_aligned_delhi: number;
  exposure_score: number;
  exposure_band: string;
  observed_delhi_pm25_ugm3: number | null;
  transport_corridor: Array<{ hour: number; latitude: number; longitude: number }>;
  plumes: Array<{
    id: string;
    origin: { latitude: number; longitude: number };
    region: string;
    frp_mw: number;
    acq_datetime: string;
    distance_to_delhi_km: number;
    bearing_to_delhi_deg: number;
    alignment_error_deg: number;
    aligned_toward_delhi: boolean;
    estimated_arrival_hours: number | null;
    exposure_contribution_index: number;
    polygon: [number, number][];
  }>;
}

export interface ValidationMetricRow {
  model_name: string;
  model_version: string;
  target: string;
  horizon_hours: number;
  regime: string;
  mae: number | null;
  rmse: number | null;
  mbe: number | null;
  r2: number | null;
  skill_vs_persistence: number | null;
  skill_vs_baseline: number | null;
  sample_count: number;
}

export interface ValidationPayload {
  has_evaluated_model: boolean;
  active_model: {
    model_name: string;
    version: string;
    architecture: string;
    trained_at: string | null;
    train_samples: number;
    val_samples: number;
    test_samples: number;
    train_period_start: string | null;
    train_period_end: string | null;
    notes: string;
  } | null;
  scatter_samples: Record<
    string,
    Array<{ actual: number; predicted: number; timestamp: string; regime: string }>
  >;
  metrics: ValidationMetricRow[];
  model_registry: Array<{
    model_name: string;
    version: string;
    architecture: string;
    status: string;
    trained_at: string | null;
    notes: string;
  }>;
  split_methodology: string;
  disclaimer: string;
}

export interface SystemStatusPayload {
  database: {
    dialect: string;
    is_sqlite_fallback: boolean;
    postgis_enabled: boolean;
    timescaledb_enabled: boolean;
  };
  counts: {
    stations: number;
    air_quality_observations: number;
    pollutant_forecasts: number;
  };
  active_model: {
    name: string;
    version: string;
    status: string;
    trained_at: string | null;
    train_samples: number;
    test_samples: number;
  };
  deep_learning_runtime: {
    convlstm: { architecture: string; pytorch_available: boolean; torch_version: string | null; note: string };
    gnn: { architecture: string; pytorch_available: boolean; torch_version: string | null; note: string };
  };
  wrf_chem: { available: boolean; status: string; reason?: string };
  data_sources: Array<{
    source_key: string;
    display_name: string;
    category: string;
    status: string;
    is_configured: boolean;
    last_success_at: string | null;
    last_attempt_at: string | null;
    records_fetched: number;
    error_message: string | null;
    config_hint: string | null;
    attribution: string | null;
  }>;
  model_registry: Array<{
    model_name: string;
    version: string;
    architecture: string;
    status: string;
    trained_at: string | null;
    train_samples: number;
    val_samples: number;
    test_samples: number;
    notes: string;
  }>;
  recent_jobs: Array<{
    job_id: string;
    kind: string;
    status: string;
    started_at: string;
    finished_at: string | null;
    error: string | null;
  }>;
}
