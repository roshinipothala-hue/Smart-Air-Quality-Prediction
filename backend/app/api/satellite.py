from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AirQualityObservation,
    CouplingState,
    DataSourceStatus,
    MonitoringStation,
    PlumeDispersionRun,
    SatelliteFireDetection,
    WeatherObservation,
)
from app.services.coupling_service import WeatherChemistryCoupler
from app.services.dispersion_service import compute_plume_dispersion
from app.services.satellite_service import SatelliteService

router = APIRouter(prefix="/api", tags=["satellite_dispersion_gis"])


@router.get("/satellite/fires")
def get_satellite_fires(
    limit: int = Query(default=250, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    src_status = db.get(DataSourceStatus, "nasa_firms_viirs")
    fires = db.scalars(
        select(SatelliteFireDetection).order_by(desc(SatelliteFireDetection.acq_datetime)).limit(limit)
    ).all()
    sat = SatelliteService()
    return {
        "status": src_status.status if src_status else ("connected" if sat.firms_configured else "not_configured"),
        "configured": sat.firms_configured,
        "count": len(fires),
        "error": src_status.error_message if src_status else None,
        "config_hint": "Set NASA_FIRMS_MAP_KEY in .env (free at https://firms.modaps.eosdis.nasa.gov/api/area/) for live VIIRS SNPP/NOAA-20 active fire detections.",
        "fires": [
            {
                "id": f.id,
                "source": f.source,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "brightness": f.brightness,
                "frp_mw": f.frp_mw,
                "confidence": f.confidence,
                "acq_datetime": f.acq_datetime.isoformat(),
                "satellite": f.satellite,
                "daynight": f.daynight,
                "distance_to_delhi_km": f.distance_to_delhi_km,
                "bearing_to_delhi_deg": f.bearing_to_delhi_deg,
                "state_region": f.state_region,
            }
            for f in fires
        ],
    }


@router.get("/dispersion/plume")
def get_dispersion_plume(db: Session = Depends(get_db)):
    wx = db.scalars(select(WeatherObservation).order_by(desc(WeatherObservation.observed_at)).limit(1)).first()
    aq = db.scalars(select(AirQualityObservation).order_by(desc(AirQualityObservation.observed_at)).limit(1)).first()
    fires_db = db.scalars(
        select(SatelliteFireDetection).order_by(desc(SatelliteFireDetection.acq_datetime)).limit(100)
    ).all()
    fires = [
        {
            "latitude": f.latitude,
            "longitude": f.longitude,
            "frp_mw": f.frp_mw,
            "acq_datetime": f.acq_datetime.isoformat(),
            "state_region": f.state_region,
        }
        for f in fires_db
    ]
    ws = wx.wind_speed_ms if (wx and wx.wind_speed_ms is not None) else 2.2
    wd = wx.wind_direction_deg if (wx and wx.wind_direction_deg is not None) else 305.0
    pbl = wx.pbl_height_m if (wx and wx.pbl_height_m is not None) else 450.0
    obs_pm25 = aq.pm25 if aq else None

    result = compute_plume_dispersion(
        fires=fires,
        wind_speed_ms=ws,
        wind_direction_from_deg=wd,
        pbl_height_m=pbl,
        observed_pm25=obs_pm25,
    )
    result["firms_configured"] = SatelliteService().firms_configured
    result["wind_source"] = wx.source if wx else "unavailable"
    return result


@router.get("/gis/air-quality")
def get_gis_air_quality(db: Session = Depends(get_db)):
    stations = db.scalars(select(MonitoringStation).order_by(MonitoringStation.city, MonitoringStation.name)).all()
    items = []
    for s in stations:
        aq = db.scalars(
            select(AirQualityObservation)
            .where(AirQualityObservation.station_id == s.id)
            .order_by(desc(AirQualityObservation.observed_at))
            .limit(1)
        ).first()
        wx = db.scalars(
            select(WeatherObservation)
            .where(WeatherObservation.station_id == s.id)
            .order_by(desc(WeatherObservation.observed_at))
            .limit(1)
        ).first()
        items.append(
            {
                "station_code": s.station_code,
                "name": s.name,
                "city": s.city,
                "state": s.state,
                "agency": s.agency,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "station_type": s.station_type,
                "observed_at": aq.observed_at.isoformat() if aq else None,
                "aqi": aq.aqi if aq else None,
                "aqi_category": aq.aqi_category if aq else "Unavailable",
                "pm25": aq.pm25 if aq else None,
                "pm10": aq.pm10 if aq else None,
                "nox": aq.nox if aq else None,
                "o3": aq.o3 if aq else None,
                "aod_550": aq.aod_550 if aq else None,
                "temperature_c": wx.temperature_c if wx else None,
                "humidity_pct": wx.relative_humidity_pct if wx else None,
                "wind_speed_ms": wx.wind_speed_ms if wx else None,
                "wind_direction_deg": wx.wind_direction_deg if wx else None,
                "pbl_height_m": wx.pbl_height_m if wx else None,
                "inversion_strength_c_per_100m": wx.inversion_strength_c_per_100m if wx else None,
                "source": aq.source if aq else "none",
            }
        )

    fires_db = db.scalars(
        select(SatelliteFireDetection).order_by(desc(SatelliteFireDetection.acq_datetime)).limit(150)
    ).all()
    return {
        "center": [28.6139, 77.2090],
        "cities_covered": ["Delhi", "Noida", "Greater Noida", "Ghaziabad", "Gurugram", "Faridabad"],
        "station_count": len(items),
        "stations": items,
        "fires": [
            {
                "latitude": f.latitude,
                "longitude": f.longitude,
                "frp_mw": f.frp_mw,
                "acq_datetime": f.acq_datetime.isoformat(),
                "state_region": f.state_region,
                "confidence": f.confidence,
            }
            for f in fires_db
        ],
    }


@router.get("/coupling/current")
def get_coupling_current(
    station_code: str = Query(default="DL_ITO"),
    db: Session = Depends(get_db),
):
    station = db.scalars(select(MonitoringStation).where(MonitoringStation.station_code == station_code)).first()
    if not station:
        station = db.scalars(select(MonitoringStation).limit(1)).first()
    if not station:
        return {"status": "empty"}

    aq = db.scalars(
        select(AirQualityObservation)
        .where(AirQualityObservation.station_id == station.id)
        .order_by(desc(AirQualityObservation.observed_at))
        .limit(1)
    ).first()
    wx = db.scalars(
        select(WeatherObservation)
        .where(WeatherObservation.station_id == station.id)
        .order_by(desc(WeatherObservation.observed_at))
        .limit(1)
    ).first()

    coupler = WeatherChemistryCoupler()
    met_state = {
        "temperature_c": wx.temperature_c if wx else 18.0,
        "relative_humidity_pct": wx.relative_humidity_pct if wx else 65.0,
        "wind_speed_ms": wx.wind_speed_ms if wx else 2.0,
        "wind_direction_deg": wx.wind_direction_deg if wx else 305.0,
        "solar_radiation_wm2": wx.solar_radiation_wm2 if wx else 280.0,
        "precipitation_mm": wx.precipitation_mm if wx else 0.0,
        "cloud_cover_pct": wx.cloud_cover_pct if wx else 15.0,
        "pbl_height_m": wx.pbl_height_m if wx else 420.0,
        "inversion_strength_c_per_100m": wx.inversion_strength_c_per_100m if wx else 0.3,
    }
    chem_state = {
        "pm25": aq.pm25 if aq else 120.0,
        "pm10": aq.pm10 if aq else 210.0,
        "nox": aq.nox if aq else 55.0,
        "o3": aq.o3 if aq else 40.0,
        "aod_550": aq.aod_550 if aq else None,
    }
    result = coupler.couple_hour(met_state, chem_state)

    # Recent coupling state time-series from DB
    cs_rows = list(
        reversed(
            db.scalars(select(CouplingState).order_by(desc(CouplingState.valid_at)).limit(48)).all()
        )
    )
    history = [
        {
            "valid_at": c.valid_at.isoformat(),
            "delta_solar_wm2": c.delta_solar_wm2,
            "delta_surface_temp_c": c.delta_surface_temp_c,
            "delta_inversion_strength": c.delta_inversion_strength,
            "delta_pbl_height_m": c.delta_pbl_height_m,
            "delta_pm25_ugm3": c.delta_pm25_ugm3,
            "delta_o3_ugm3": c.delta_o3_ugm3,
            "feedback_gain": c.feedback_gain,
            "iterations": c.iteration_count,
        }
        for c in cs_rows
    ]
    return {
        "station": {"station_code": station.station_code, "name": station.name, "city": station.city},
        "observed_at": aq.observed_at.isoformat() if aq else None,
        "source": aq.source if aq else "none",
        "current_coupling": result,
        "forecast_coupling_series": history,
    }


@router.post("/coupling/simulate")
def simulate_coupling(payload: dict):
    """Run an interactive what-if simulation on the two-way coupling engine."""
    coupler = WeatherChemistryCoupler()
    met_state = {
        "temperature_c": float(payload.get("temperature_c", 14.0)),
        "relative_humidity_pct": float(payload.get("relative_humidity_pct", 78.0)),
        "wind_speed_ms": float(payload.get("wind_speed_ms", 1.4)),
        "wind_direction_deg": float(payload.get("wind_direction_deg", 310.0)),
        "solar_radiation_wm2": float(payload.get("solar_radiation_wm2", 320.0)),
        "precipitation_mm": float(payload.get("precipitation_mm", 0.0)),
        "cloud_cover_pct": float(payload.get("cloud_cover_pct", 10.0)),
        "pbl_height_m": float(payload.get("pbl_height_m", 320.0)),
        "inversion_strength_c_per_100m": float(payload.get("inversion_strength_c_per_100m", 0.55)),
    }
    chem_state = {
        "pm25": float(payload.get("pm25", 220.0)),
        "pm10": float(payload.get("pm10", 360.0)),
        "nox": float(payload.get("nox", 85.0)),
        "o3": float(payload.get("o3", 38.0)),
    }
    return coupler.couple_hour(met_state, chem_state, max_iterations=int(payload.get("max_iterations", 6)))
