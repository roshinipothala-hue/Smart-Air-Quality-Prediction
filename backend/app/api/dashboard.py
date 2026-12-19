from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AirQualityObservation,
    CouplingState,
    DataSourceStatus,
    InversionObservation,
    ModelVersion,
    MonitoringStation,
    PollutantForecast,
    WeatherObservation,
)
from app.utils.aqi import aqi_category
from app.utils.meteorology import cardinal_direction

router = APIRouter(prefix="/api", tags=["dashboard"])


def _latest_station(db: Session, station_code: str | None = None) -> MonitoringStation | None:
    if station_code:
        st = db.scalars(select(MonitoringStation).where(MonitoringStation.station_code == station_code)).first()
        if st:
            return st
    return db.scalars(
        select(MonitoringStation).where(MonitoringStation.station_code == "DL_ITO")
    ).first() or db.scalars(select(MonitoringStation).limit(1)).first()


@router.get("/dashboard")
def get_dashboard(
    station_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    station = _latest_station(db, station_code)
    if not station:
        return {"status": "empty", "message": "No monitoring stations loaded."}

    aq_obs = db.scalars(
        select(AirQualityObservation)
        .where(AirQualityObservation.station_id == station.id)
        .order_by(desc(AirQualityObservation.observed_at))
        .limit(1)
    ).first()

    wx_obs = db.scalars(
        select(WeatherObservation)
        .where(WeatherObservation.station_id == station.id)
        .order_by(desc(WeatherObservation.observed_at))
        .limit(1)
    ).first()

    inv_obs = db.scalars(
        select(InversionObservation)
        .where(InversionObservation.station_id == station.id)
        .order_by(desc(InversionObservation.observed_at))
        .limit(1)
    ).first()

    # Fallback inversion from any city anchor if selected station doesn't have one
    if inv_obs is None:
        inv_obs = db.scalars(
            select(InversionObservation).order_by(desc(InversionObservation.observed_at)).limit(1)
        ).first()

    # Latest forecast run for this station
    latest_fcst_row = db.scalars(
        select(PollutantForecast)
        .where(PollutantForecast.station_id == station.id)
        .order_by(desc(PollutantForecast.issued_at))
        .limit(1)
    ).first()

    fcst_series: list[dict[str, Any]] = []
    if latest_fcst_row:
        rows = db.scalars(
            select(PollutantForecast)
            .where(
                PollutantForecast.run_id == latest_fcst_row.run_id,
                PollutantForecast.station_id == station.id,
            )
            .order_by(PollutantForecast.horizon_hour)
        ).all()
        for r in rows:
            fcst_series.append(
                {
                    "horizon_hour": r.horizon_hour,
                    "valid_at": r.valid_at.isoformat(),
                    "pm25": r.pm25,
                    "pm25_lower": r.pm25_lower,
                    "pm25_upper": r.pm25_upper,
                    "pm10": r.pm10,
                    "pm10_lower": r.pm10_lower,
                    "pm10_upper": r.pm10_upper,
                    "nox": r.nox,
                    "nox_lower": r.nox_lower,
                    "nox_upper": r.nox_upper,
                    "o3": r.o3,
                    "o3_lower": r.o3_lower,
                    "o3_upper": r.o3_upper,
                    "aqi": r.aqi,
                    "aqi_lower": r.aqi_lower,
                    "aqi_upper": r.aqi_upper,
                    "aqi_category": r.aqi_category,
                    "temperature_c": r.temperature_c,
                    "humidity_pct": r.humidity_pct,
                    "wind_speed_ms": r.wind_speed_ms,
                    "wind_direction_deg": r.wind_direction_deg,
                    "solar_radiation_wm2": r.solar_radiation_wm2,
                    "pbl_height_m": r.pbl_height_m,
                    "inversion_strength_c_per_100m": r.inversion_strength_c_per_100m,
                    "coupling_delta_pm25": r.coupling_delta_pm25,
                    "coupling_delta_pbl_m": r.coupling_delta_pbl_m,
                }
            )

    # Historical 24h observations for context overlay
    hist_rows = list(
        reversed(
            db.scalars(
                select(AirQualityObservation)
                .where(AirQualityObservation.station_id == station.id)
                .order_by(desc(AirQualityObservation.observed_at))
                .limit(24)
            ).all()
        )
    )
    history = [
        {
            "observed_at": h.observed_at.isoformat(),
            "pm25": h.pm25,
            "pm10": h.pm10,
            "nox": h.nox,
            "o3": h.o3,
            "aqi": h.aqi,
            "source": h.source,
        }
        for h in hist_rows
    ]

    latest_model = db.scalars(
        select(ModelVersion)
        .where(ModelVersion.status == "trained")
        .order_by(desc(ModelVersion.trained_at))
        .limit(1)
    ).first()

    latest_coupling = db.scalars(
        select(CouplingState).order_by(desc(CouplingState.valid_at)).limit(1)
    ).first()

    sources = db.scalars(select(DataSourceStatus)).all()
    connected_sources = sum(1 for s in sources if s.status == "connected")

    return {
        "station": {
            "station_code": station.station_code,
            "name": station.name,
            "city": station.city,
            "agency": station.agency,
            "latitude": station.latitude,
            "longitude": station.longitude,
        },
        "current": {
            "aqi": aq_obs.aqi if aq_obs else None,
            "aqi_category": aq_obs.aqi_category if aq_obs else aqi_category(None),
            "dominant_pollutant": aq_obs.dominant_pollutant if aq_obs else None,
            "pm25": aq_obs.pm25 if aq_obs else None,
            "pm10": aq_obs.pm10 if aq_obs else None,
            "nox": aq_obs.nox if aq_obs else None,
            "no2": aq_obs.no2 if aq_obs else None,
            "o3": aq_obs.o3 if aq_obs else None,
            "aod_550": aq_obs.aod_550 if aq_obs else None,
            "temperature_c": wx_obs.temperature_c if wx_obs else None,
            "relative_humidity_pct": wx_obs.relative_humidity_pct if wx_obs else None,
            "wind_speed_ms": wx_obs.wind_speed_ms if wx_obs else None,
            "wind_direction_deg": wx_obs.wind_direction_deg if wx_obs else None,
            "wind_cardinal": cardinal_direction(wx_obs.wind_direction_deg if wx_obs else None),
            "solar_radiation_wm2": wx_obs.solar_radiation_wm2 if wx_obs else None,
            "pbl_height_m": wx_obs.pbl_height_m if wx_obs else None,
            "inversion_strength_c_per_100m": wx_obs.inversion_strength_c_per_100m if wx_obs else None,
            "inversion_classification": inv_obs.classification if inv_obs else "Unavailable",
            "stability_class": wx_obs.stability_class if wx_obs else "Unavailable",
            "data_source": aq_obs.source if aq_obs else "none",
            "weather_source": wx_obs.source if wx_obs else "none",
            "is_pbl_estimated": wx_obs.is_estimated if wx_obs else True,
            "units": {
                "pm25": "µg/m³",
                "pm10": "µg/m³",
                "nox": "µg/m³ (est.)",
                "o3": "µg/m³",
                "temperature_c": "°C",
                "relative_humidity_pct": "%",
                "wind_speed_ms": "m/s",
                "solar_radiation_wm2": "W/m²",
                "pbl_height_m": "m",
                "inversion_strength_c_per_100m": "°C/100m",
            },
        },
        "timestamps": {
            "last_data_update": aq_obs.observed_at.isoformat() if aq_obs else None,
            "last_weather_update": wx_obs.observed_at.isoformat() if wx_obs else None,
            "forecast_generated_at": latest_fcst_row.issued_at.isoformat() if latest_fcst_row else None,
            "server_time_utc": datetime.now(timezone.utc).isoformat(),
        },
        "model_status": {
            "active_model": latest_fcst_row.model_name if latest_fcst_row else (latest_model.model_name if latest_model else "CAMS_NWP_Uncalibrated"),
            "model_version": latest_fcst_row.model_version if latest_fcst_row else (latest_model.version if latest_model else "nwp-live"),
            "coupling_mode": latest_fcst_row.coupling_mode if latest_fcst_row else "physics_guided_ml_approximation",
            "run_id": latest_fcst_row.run_id if latest_fcst_row else None,
            "ml_trained": latest_model is not None,
            "connected_sources": connected_sources,
            "total_sources": len(sources),
            "data_quality": "live_cams_gridded" if (aq_obs and "cams" in aq_obs.source) else "no_data",
            "coupling_snapshot": {
                "delta_pm25": latest_coupling.delta_pm25_ugm3,
                "delta_pbl_m": latest_coupling.delta_pbl_height_m,
                "delta_solar_wm2": latest_coupling.delta_solar_wm2,
                "delta_temp_c": latest_coupling.delta_surface_temp_c,
                "feedback_gain": latest_coupling.feedback_gain,
            }
            if latest_coupling
            else None,
        },
        "forecast_72h": fcst_series,
        "recent_observations": history,
    }
