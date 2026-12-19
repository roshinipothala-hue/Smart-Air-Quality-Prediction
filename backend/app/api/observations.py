from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AirQualityObservation, MonitoringStation, WeatherObservation

router = APIRouter(prefix="/api", tags=["observations"])


@router.get("/stations")
def list_stations(city: str | None = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(MonitoringStation).order_by(MonitoringStation.city, MonitoringStation.name)
    if city:
        stmt = stmt.where(MonitoringStation.city == city)
    stations = db.scalars(stmt).all()

    results = []
    for s in stations:
        latest_aq = db.scalars(
            select(AirQualityObservation)
            .where(AirQualityObservation.station_id == s.id)
            .order_by(desc(AirQualityObservation.observed_at))
            .limit(1)
        ).first()
        results.append(
            {
                "id": s.id,
                "station_code": s.station_code,
                "name": s.name,
                "city": s.city,
                "state": s.state,
                "agency": s.agency,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "elevation_m": s.elevation_m,
                "station_type": s.station_type,
                "is_active": s.is_active,
                "latest_observation": {
                    "observed_at": latest_aq.observed_at.isoformat(),
                    "aqi": latest_aq.aqi,
                    "aqi_category": latest_aq.aqi_category,
                    "pm25": latest_aq.pm25,
                    "pm10": latest_aq.pm10,
                    "nox": latest_aq.nox,
                    "o3": latest_aq.o3,
                    "source": latest_aq.source,
                }
                if latest_aq
                else None,
            }
        )
    return {"count": len(results), "stations": results}


@router.get("/observations")
def get_observations(
    station_code: str = Query(default="DL_ITO"),
    limit: int = Query(default=48, ge=1, le=240),
    db: Session = Depends(get_db),
):
    station = db.scalars(
        select(MonitoringStation).where(MonitoringStation.station_code == station_code)
    ).first()
    if not station:
        return {"station": None, "observations": []}

    aq_rows = list(
        reversed(
            db.scalars(
                select(AirQualityObservation)
                .where(AirQualityObservation.station_id == station.id)
                .order_by(desc(AirQualityObservation.observed_at))
                .limit(limit)
            ).all()
        )
    )
    wx_rows = db.scalars(
        select(WeatherObservation)
        .where(WeatherObservation.station_id == station.id)
        .order_by(desc(WeatherObservation.observed_at))
        .limit(limit)
    ).all()
    wx_map = {w.observed_at.replace(minute=0, second=0, microsecond=0).isoformat(): w for w in wx_rows}

    items = []
    for a in aq_rows:
        key = a.observed_at.replace(minute=0, second=0, microsecond=0).isoformat()
        w = wx_map.get(key)
        items.append(
            {
                "observed_at": a.observed_at.isoformat(),
                "pm25": a.pm25,
                "pm10": a.pm10,
                "no2": a.no2,
                "nox": a.nox,
                "o3": a.o3,
                "so2": a.so2,
                "co": a.co,
                "aod_550": a.aod_550,
                "aqi": a.aqi,
                "aqi_category": a.aqi_category,
                "source": a.source,
                "temperature_c": w.temperature_c if w else None,
                "humidity_pct": w.relative_humidity_pct if w else None,
                "wind_speed_ms": w.wind_speed_ms if w else None,
                "wind_direction_deg": w.wind_direction_deg if w else None,
                "solar_radiation_wm2": w.solar_radiation_wm2 if w else None,
                "pbl_height_m": w.pbl_height_m if w else None,
                "inversion_strength_c_per_100m": w.inversion_strength_c_per_100m if w else None,
            }
        )
    return {
        "station": {
            "station_code": station.station_code,
            "name": station.name,
            "city": station.city,
        },
        "count": len(items),
        "observations": items,
    }
