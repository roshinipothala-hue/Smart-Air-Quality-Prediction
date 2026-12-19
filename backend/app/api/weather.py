from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MonitoringStation, WeatherForecast, WeatherObservation
from app.utils.meteorology import cardinal_direction

router = APIRouter(prefix="/api/weather", tags=["weather"])


@router.get("/current")
def weather_current(
    station_code: str = Query(default="DL_ITO"),
    db: Session = Depends(get_db),
):
    station = db.scalars(select(MonitoringStation).where(MonitoringStation.station_code == station_code)).first()
    if not station:
        station = db.scalars(select(MonitoringStation).limit(1)).first()
    if not station:
        return {"status": "empty", "data": None}

    wx = db.scalars(
        select(WeatherObservation)
        .where(WeatherObservation.station_id == station.id)
        .order_by(desc(WeatherObservation.observed_at))
        .limit(1)
    ).first()
    if not wx:
        return {"status": "empty", "station": station.station_code, "data": None}

    return {
        "station": {"station_code": station.station_code, "name": station.name, "city": station.city},
        "observed_at": wx.observed_at.isoformat(),
        "temperature_c": wx.temperature_c,
        "relative_humidity_pct": wx.relative_humidity_pct,
        "wind_speed_ms": wx.wind_speed_ms,
        "wind_direction_deg": wx.wind_direction_deg,
        "wind_cardinal": cardinal_direction(wx.wind_direction_deg),
        "wind_speed_80m_ms": wx.wind_speed_80m_ms,
        "solar_radiation_wm2": wx.solar_radiation_wm2,
        "direct_radiation_wm2": wx.direct_radiation_wm2,
        "surface_pressure_hpa": wx.surface_pressure_hpa,
        "precipitation_mm": wx.precipitation_mm,
        "cloud_cover_pct": wx.cloud_cover_pct,
        "pbl_height_m": wx.pbl_height_m,
        "inversion_strength_c_per_100m": wx.inversion_strength_c_per_100m,
        "stability_class": wx.stability_class,
        "source": wx.source,
        "is_pbl_estimated": wx.is_estimated,
    }


@router.get("/forecast")
def weather_forecast(
    station_code: str = Query(default="DL_ITO"),
    db: Session = Depends(get_db),
):
    station = db.scalars(select(MonitoringStation).where(MonitoringStation.station_code == station_code)).first()
    if not station:
        return {"station": None, "forecast": []}
    latest = db.scalars(
        select(WeatherForecast)
        .where(WeatherForecast.station_id == station.id)
        .order_by(desc(WeatherForecast.issued_at))
        .limit(1)
    ).first()
    if not latest:
        return {"station": station.station_code, "run_id": None, "forecast": []}
    rows = db.scalars(
        select(WeatherForecast)
        .where(WeatherForecast.run_id == latest.run_id, WeatherForecast.station_id == station.id)
        .order_by(WeatherForecast.horizon_hour)
    ).all()
    return {
        "station": station.station_code,
        "run_id": latest.run_id,
        "issued_at": latest.issued_at.isoformat(),
        "forecast": [
            {
                "horizon_hour": r.horizon_hour,
                "valid_at": r.valid_at.isoformat(),
                "temperature_c": r.temperature_c,
                "relative_humidity_pct": r.relative_humidity_pct,
                "wind_speed_ms": r.wind_speed_ms,
                "wind_direction_deg": r.wind_direction_deg,
                "solar_radiation_wm2": r.solar_radiation_wm2,
                "pbl_height_m": r.pbl_height_m,
                "inversion_strength_c_per_100m": r.inversion_strength_c_per_100m,
                "stability_class": r.stability_class,
                "is_coupled_adjusted": r.is_coupled_adjusted,
                "source": r.source,
            }
            for r in rows
        ],
    }
