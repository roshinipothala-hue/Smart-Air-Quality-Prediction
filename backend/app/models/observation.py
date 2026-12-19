from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AirQualityObservation(Base):
    __tablename__ = "air_quality_observations"
    __table_args__ = (Index("idx_aq_obs_station_time", "station_id", "observed_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_stations.id", ondelete="CASCADE"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    pm25: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm10: Mapped[float | None] = mapped_column(Float, nullable=True)
    no2: Mapped[float | None] = mapped_column(Float, nullable=True)
    nox: Mapped[float | None] = mapped_column(Float, nullable=True)
    o3: Mapped[float | None] = mapped_column(Float, nullable=True)
    so2: Mapped[float | None] = mapped_column(Float, nullable=True)
    co: Mapped[float | None] = mapped_column(Float, nullable=True)
    aod_550: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dominant_pollutant: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(32), default="verified")
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    units_json: Mapped[dict] = mapped_column(JSON, default=dict)


class PollutantObservation(Base):
    __tablename__ = "pollutant_observations"
    __table_args__ = (
        Index("idx_poll_obs_lookup", "station_id", "pollutant", "observed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_stations.id", ondelete="CASCADE"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pollutant: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(32), default="verified")


class InversionObservation(Base):
    __tablename__ = "inversion_observations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    surface_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    inversion_top_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    inversion_base_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    inversion_top_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    inversion_strength_c_per_100m: Mapped[float | None] = mapped_column(Float, nullable=True)
    pbl_height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    classification: Mapped[str] = mapped_column(String(48), nullable=False)
    stability_class: Mapped[str | None] = mapped_column(String(32), nullable=True)
    richardson_bulk: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    accumulation_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    profile_json: Mapped[list] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=True)


class SatelliteFireDetection(Base):
    __tablename__ = "satellite_fire_detections"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(48), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    brightness: Mapped[float | None] = mapped_column(Float, nullable=True)
    frp_mw: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[str | None] = mapped_column(String(16), nullable=True)
    acq_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    satellite: Mapped[str | None] = mapped_column(String(32), nullable=True)
    daynight: Mapped[str | None] = mapped_column(String(4), nullable=True)
    distance_to_delhi_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    bearing_to_delhi_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    state_region: Mapped[str | None] = mapped_column(String(80), nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
