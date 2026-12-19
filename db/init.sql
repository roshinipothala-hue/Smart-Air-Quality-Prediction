-- PostgreSQL + PostGIS (+ optional TimescaleDB) Schema
-- Coupled Weather-Chemistry Forecasting System for Urban Air Quality (Delhi NCR)

CREATE EXTENSION IF NOT EXISTS postgis;

DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS timescaledb;
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'TimescaleDB extension not available; continuing with standard PostgreSQL + PostGIS tables.';
END $$;

CREATE TABLE IF NOT EXISTS monitoring_stations (
    id SERIAL PRIMARY KEY,
    station_code VARCHAR(64) UNIQUE NOT NULL,
    name VARCHAR(180) NOT NULL,
    city VARCHAR(80) NOT NULL,
    state VARCHAR(80) NOT NULL,
    agency VARCHAR(64) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    elevation_m DOUBLE PRECISION DEFAULT 216.0,
    location GEOGRAPHY(Point, 4326),
    station_type VARCHAR(48) DEFAULT 'urban_background',
    is_active BOOLEAN DEFAULT TRUE,
    metadata_json JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stations_city ON monitoring_stations(city);
CREATE INDEX IF NOT EXISTS idx_stations_geom ON monitoring_stations USING GIST(location);

CREATE TABLE IF NOT EXISTS air_quality_observations (
    id BIGSERIAL,
    station_id INTEGER NOT NULL REFERENCES monitoring_stations(id) ON DELETE CASCADE,
    observed_at TIMESTAMPTZ NOT NULL,
    pm25 DOUBLE PRECISION,
    pm10 DOUBLE PRECISION,
    no2 DOUBLE PRECISION,
    nox DOUBLE PRECISION,
    o3 DOUBLE PRECISION,
    so2 DOUBLE PRECISION,
    co DOUBLE PRECISION,
    aod_550 DOUBLE PRECISION,
    aqi DOUBLE PRECISION,
    aqi_category VARCHAR(32),
    dominant_pollutant VARCHAR(16),
    source VARCHAR(64) NOT NULL,
    quality_flag VARCHAR(32) DEFAULT 'verified',
    is_estimated BOOLEAN DEFAULT FALSE,
    units_json JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (id, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_aq_obs_station_time ON air_quality_observations(station_id, observed_at DESC);

CREATE TABLE IF NOT EXISTS pollutant_observations (
    id BIGSERIAL,
    station_id INTEGER NOT NULL REFERENCES monitoring_stations(id) ON DELETE CASCADE,
    observed_at TIMESTAMPTZ NOT NULL,
    pollutant VARCHAR(16) NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    unit VARCHAR(16) NOT NULL,
    source VARCHAR(64) NOT NULL,
    quality_flag VARCHAR(32) DEFAULT 'verified',
    PRIMARY KEY (id, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_poll_obs_lookup ON pollutant_observations(station_id, pollutant, observed_at DESC);

CREATE TABLE IF NOT EXISTS weather_observations (
    id BIGSERIAL,
    station_id INTEGER NOT NULL REFERENCES monitoring_stations(id) ON DELETE CASCADE,
    observed_at TIMESTAMPTZ NOT NULL,
    temperature_c DOUBLE PRECISION,
    temp_850hpa_c DOUBLE PRECISION,
    temp_925hpa_c DOUBLE PRECISION,
    temp_950hpa_c DOUBLE PRECISION,
    temp_1000hpa_c DOUBLE PRECISION,
    relative_humidity_pct DOUBLE PRECISION,
    wind_speed_ms DOUBLE PRECISION,
    wind_direction_deg DOUBLE PRECISION,
    wind_speed_80m_ms DOUBLE PRECISION,
    wind_direction_80m_deg DOUBLE PRECISION,
    solar_radiation_wm2 DOUBLE PRECISION,
    direct_radiation_wm2 DOUBLE PRECISION,
    surface_pressure_hpa DOUBLE PRECISION,
    precipitation_mm DOUBLE PRECISION,
    cloud_cover_pct DOUBLE PRECISION,
    pbl_height_m DOUBLE PRECISION,
    inversion_strength_c_per_100m DOUBLE PRECISION,
    inversion_layer_height_m DOUBLE PRECISION,
    stability_class VARCHAR(32),
    source VARCHAR(64) NOT NULL,
    is_estimated BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (id, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_weather_obs_station_time ON weather_observations(station_id, observed_at DESC);

CREATE TABLE IF NOT EXISTS weather_forecasts (
    id BIGSERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    station_id INTEGER NOT NULL REFERENCES monitoring_stations(id) ON DELETE CASCADE,
    issued_at TIMESTAMPTZ NOT NULL,
    valid_at TIMESTAMPTZ NOT NULL,
    horizon_hour INTEGER NOT NULL,
    temperature_c DOUBLE PRECISION,
    relative_humidity_pct DOUBLE PRECISION,
    wind_speed_ms DOUBLE PRECISION,
    wind_direction_deg DOUBLE PRECISION,
    solar_radiation_wm2 DOUBLE PRECISION,
    pbl_height_m DOUBLE PRECISION,
    inversion_strength_c_per_100m DOUBLE PRECISION,
    stability_class VARCHAR(32),
    source VARCHAR(64) NOT NULL,
    is_coupled_adjusted BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_weather_fcst_run ON weather_forecasts(run_id, station_id, horizon_hour);

CREATE TABLE IF NOT EXISTS pollutant_forecasts (
    id BIGSERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    station_id INTEGER NOT NULL REFERENCES monitoring_stations(id) ON DELETE CASCADE,
    issued_at TIMESTAMPTZ NOT NULL,
    valid_at TIMESTAMPTZ NOT NULL,
    horizon_hour INTEGER NOT NULL,
    pm25 DOUBLE PRECISION,
    pm25_lower DOUBLE PRECISION,
    pm25_upper DOUBLE PRECISION,
    pm10 DOUBLE PRECISION,
    pm10_lower DOUBLE PRECISION,
    pm10_upper DOUBLE PRECISION,
    nox DOUBLE PRECISION,
    nox_lower DOUBLE PRECISION,
    nox_upper DOUBLE PRECISION,
    o3 DOUBLE PRECISION,
    o3_lower DOUBLE PRECISION,
    o3_upper DOUBLE PRECISION,
    aqi DOUBLE PRECISION,
    aqi_lower DOUBLE PRECISION,
    aqi_upper DOUBLE PRECISION,
    aqi_category VARCHAR(32),
    temperature_c DOUBLE PRECISION,
    humidity_pct DOUBLE PRECISION,
    wind_speed_ms DOUBLE PRECISION,
    wind_direction_deg DOUBLE PRECISION,
    solar_radiation_wm2 DOUBLE PRECISION,
    pbl_height_m DOUBLE PRECISION,
    inversion_strength_c_per_100m DOUBLE PRECISION,
    model_name VARCHAR(80) NOT NULL,
    model_version VARCHAR(32) NOT NULL,
    coupling_mode VARCHAR(48) NOT NULL,
    coupling_delta_pm25 DOUBLE PRECISION DEFAULT 0.0,
    coupling_delta_pbl_m DOUBLE PRECISION DEFAULT 0.0,
    coupling_delta_solar_wm2 DOUBLE PRECISION DEFAULT 0.0,
    coupling_delta_temp_c DOUBLE PRECISION DEFAULT 0.0
);

CREATE INDEX IF NOT EXISTS idx_poll_fcst_run ON pollutant_forecasts(run_id, station_id, horizon_hour);

CREATE TABLE IF NOT EXISTS inversion_observations (
    id BIGSERIAL PRIMARY KEY,
    station_id INTEGER NOT NULL REFERENCES monitoring_stations(id) ON DELETE CASCADE,
    observed_at TIMESTAMPTZ NOT NULL,
    surface_temp_c DOUBLE PRECISION,
    inversion_top_temp_c DOUBLE PRECISION,
    inversion_base_m DOUBLE PRECISION,
    inversion_top_m DOUBLE PRECISION,
    inversion_strength_c_per_100m DOUBLE PRECISION,
    pbl_height_m DOUBLE PRECISION,
    classification VARCHAR(48) NOT NULL,
    stability_class VARCHAR(32),
    richardson_bulk DOUBLE PRECISION,
    wind_speed_ms DOUBLE PRECISION,
    accumulation_index DOUBLE PRECISION,
    profile_json JSONB DEFAULT '[]'::jsonb,
    source VARCHAR(64) NOT NULL,
    is_estimated BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS satellite_fire_detections (
    id BIGSERIAL PRIMARY KEY,
    source VARCHAR(48) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    location GEOGRAPHY(Point, 4326),
    brightness DOUBLE PRECISION,
    frp_mw DOUBLE PRECISION,
    confidence VARCHAR(16),
    acq_datetime TIMESTAMPTZ NOT NULL,
    satellite VARCHAR(32),
    daynight VARCHAR(4),
    distance_to_delhi_km DOUBLE PRECISION,
    bearing_to_delhi_deg DOUBLE PRECISION,
    state_region VARCHAR(80),
    ingested_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fire_acq ON satellite_fire_detections(acq_datetime DESC);
CREATE INDEX IF NOT EXISTS idx_fire_geom ON satellite_fire_detections USING GIST(location);

CREATE TABLE IF NOT EXISTS plume_dispersion_runs (
    id BIGSERIAL PRIMARY KEY,
    run_id VARCHAR(64) UNIQUE NOT NULL,
    generated_at TIMESTAMPTZ DEFAULT NOW(),
    wind_speed_ms DOUBLE PRECISION,
    wind_direction_deg DOUBLE PRECISION,
    pbl_height_m DOUBLE PRECISION,
    fire_count INTEGER DEFAULT 0,
    exposure_score DOUBLE PRECISION,
    model_type VARCHAR(64) NOT NULL,
    payload_json JSONB DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS coupling_states (
    id BIGSERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    station_id INTEGER REFERENCES monitoring_stations(id) ON DELETE SET NULL,
    valid_at TIMESTAMPTZ NOT NULL,
    iteration_count INTEGER NOT NULL,
    converged BOOLEAN DEFAULT TRUE,
    coupling_mode VARCHAR(64) NOT NULL,
    delta_solar_wm2 DOUBLE PRECISION,
    delta_surface_temp_c DOUBLE PRECISION,
    delta_inversion_strength DOUBLE PRECISION,
    delta_pbl_height_m DOUBLE PRECISION,
    delta_pm25_ugm3 DOUBLE PRECISION,
    delta_o3_ugm3 DOUBLE PRECISION,
    feedback_gain DOUBLE PRECISION,
    assumptions_json JSONB DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS model_versions (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(80) NOT NULL,
    version VARCHAR(32) NOT NULL,
    architecture VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    trained_at TIMESTAMPTZ,
    train_samples INTEGER DEFAULT 0,
    val_samples INTEGER DEFAULT 0,
    test_samples INTEGER DEFAULT 0,
    train_period_start TIMESTAMPTZ,
    train_period_end TIMESTAMPTZ,
    artifact_path VARCHAR(256),
    notes TEXT,
    metrics_json JSONB DEFAULT '{}'::jsonb,
    UNIQUE (model_name, version)
);

CREATE TABLE IF NOT EXISTS model_validation_metrics (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(80) NOT NULL,
    model_version VARCHAR(32) NOT NULL,
    target VARCHAR(16) NOT NULL,
    horizon_hours INTEGER NOT NULL,
    regime VARCHAR(32) DEFAULT 'all',
    mae DOUBLE PRECISION,
    rmse DOUBLE PRECISION,
    mbe DOUBLE PRECISION,
    r2 DOUBLE PRECISION,
    skill_vs_persistence DOUBLE PRECISION,
    skill_vs_baseline DOUBLE PRECISION,
    sample_count INTEGER NOT NULL,
    evaluated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS data_source_status (
    source_key VARCHAR(64) PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    category VARCHAR(48) NOT NULL,
    status VARCHAR(32) NOT NULL,
    is_configured BOOLEAN DEFAULT FALSE,
    last_success_at TIMESTAMPTZ,
    last_attempt_at TIMESTAMPTZ,
    records_fetched INTEGER DEFAULT 0,
    error_message TEXT,
    config_hint TEXT,
    attribution TEXT
);

-- Convert time-series tables to hypertables if TimescaleDB is installed
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
        PERFORM create_hypertable('air_quality_observations', 'observed_at', if_not_exists => TRUE);
        PERFORM create_hypertable('pollutant_observations', 'observed_at', if_not_exists => TRUE);
        PERFORM create_hypertable('weather_observations', 'observed_at', if_not_exists => TRUE);
    END IF;
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Skipping hypertable creation: %', SQLERRM;
END $$;
