from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PollutantForecast(Base):
    __tablename__ = "pollutant_forecasts"
    __table_args__ = (Index("idx_poll_fcst_run", "run_id", "station_id", "horizon_hour"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_stations.id", ondelete="CASCADE"), nullable=False
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    horizon_hour: Mapped[int] = mapped_column(Integer, nullable=False)
    pm25: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm25_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm25_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm10: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm10_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm10_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    nox: Mapped[float | None] = mapped_column(Float, nullable=True)
    nox_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    nox_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    o3: Mapped[float | None] = mapped_column(Float, nullable=True)
    o3_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    o3_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi_lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi_upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    solar_radiation_wm2: Mapped[float | None] = mapped_column(Float, nullable=True)
    pbl_height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    inversion_strength_c_per_100m: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    coupling_mode: Mapped[str] = mapped_column(String(48), nullable=False)
    coupling_delta_pm25: Mapped[float] = mapped_column(Float, default=0.0)
    coupling_delta_pbl_m: Mapped[float] = mapped_column(Float, default=0.0)
    coupling_delta_solar_wm2: Mapped[float] = mapped_column(Float, default=0.0)
    coupling_delta_temp_c: Mapped[float] = mapped_column(Float, default=0.0)


class CouplingState(Base):
    __tablename__ = "coupling_states"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    station_id: Mapped[int | None] = mapped_column(
        ForeignKey("monitoring_stations.id", ondelete="SET NULL"), nullable=True
    )
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    iteration_count: Mapped[int] = mapped_column(Integer, nullable=False)
    converged: Mapped[bool] = mapped_column(Boolean, default=True)
    coupling_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    delta_solar_wm2: Mapped[float] = mapped_column(Float, default=0.0)
    delta_surface_temp_c: Mapped[float] = mapped_column(Float, default=0.0)
    delta_inversion_strength: Mapped[float] = mapped_column(Float, default=0.0)
    delta_pbl_height_m: Mapped[float] = mapped_column(Float, default=0.0)
    delta_pm25_ugm3: Mapped[float] = mapped_column(Float, default=0.0)
    delta_o3_ugm3: Mapped[float] = mapped_column(Float, default=0.0)
    feedback_gain: Mapped[float] = mapped_column(Float, default=0.0)
    assumptions_json: Mapped[dict] = mapped_column(JSON, default=dict)


class PlumeDispersionRun(Base):
    __tablename__ = "plume_dispersion_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    wind_speed_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    pbl_height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    fire_count: Mapped[int] = mapped_column(Integer, default=0)
    exposure_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("model_name", "version", name="uq_model_version"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    architecture: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    trained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    train_samples: Mapped[int] = mapped_column(Integer, default=0)
    val_samples: Mapped[int] = mapped_column(Integer, default=0)
    test_samples: Mapped[int] = mapped_column(Integer, default=0)
    train_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    train_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    artifact_path: Mapped[str | None] = mapped_column(String(256), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ModelValidationMetric(Base):
    __tablename__ = "model_validation_metrics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    target: Mapped[str] = mapped_column(String(16), nullable=False)
    horizon_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    regime: Mapped[str] = mapped_column(String(32), default="all")
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    mbe: Mapped[float | None] = mapped_column(Float, nullable=True)
    r2: Mapped[float | None] = mapped_column(Float, nullable=True)
    skill_vs_persistence: Mapped[float | None] = mapped_column(Float, nullable=True)
    skill_vs_baseline: Mapped[float | None] = mapped_column(Float, nullable=True)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class DataSourceStatus(Base):
    __tablename__ = "data_source_status"

    source_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_configured: Mapped[bool] = mapped_column(Boolean, default=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    records_fetched: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)
