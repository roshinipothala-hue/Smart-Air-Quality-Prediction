from __future__ import annotations

import csv
import io
import threading

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api import complete_job, create_job
from app.database import SessionLocal, get_db
from app.models import AirQualityObservation, MonitoringStation, PollutantForecast
from app.schemas.api import ForecastGenerateRequest
from app.services.forecasting_service import generate_72h_forecast

router = APIRouter(prefix="/api/forecast", tags=["forecast"])


def _run_forecast_job(job_id: str, req: ForecastGenerateRequest) -> None:
    db = SessionLocal()
    try:
        res = generate_72h_forecast(
            db=db,
            station_code=req.station_code,
            enable_coupling=req.enable_coupling,
            max_iterations=req.max_iterations,
        )
        complete_job(job_id, result=res)
    except Exception as exc:
        complete_job(job_id, error=str(exc))
    finally:
        db.close()


@router.get("/72h")
def get_forecast_72h(
    station_code: str = Query(default="DL_ITO"),
    format: str = Query(default="json"),
    db: Session = Depends(get_db),
):
    station = db.scalars(
        select(MonitoringStation).where(MonitoringStation.station_code == station_code)
    ).first()
    if not station:
        raise HTTPException(status_code=404, detail=f"Station {station_code} not found")

    latest = db.scalars(
        select(PollutantForecast)
        .where(PollutantForecast.station_id == station.id)
        .order_by(desc(PollutantForecast.issued_at))
        .limit(1)
    ).first()

    if not latest:
        return {
            "station": {"station_code": station.station_code, "name": station.name, "city": station.city},
            "run_id": None,
            "hourly": [],
            "observed_comparison": [],
            "segments": {"h0_24": {}, "h24_48": {}, "h48_72": {}},
        }

    rows = db.scalars(
        select(PollutantForecast)
        .where(PollutantForecast.run_id == latest.run_id, PollutantForecast.station_id == station.id)
        .order_by(PollutantForecast.horizon_hour)
    ).all()

    hourly = [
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
            "coupling_delta_solar_wm2": r.coupling_delta_solar_wm2,
            "coupling_delta_temp_c": r.coupling_delta_temp_c,
        }
        for r in rows
    ]

    if format.lower() == "csv":
        buf = io.StringIO()
        if hourly:
            writer = csv.DictWriter(buf, fieldnames=list(hourly[0].keys()))
            writer.writeheader()
            writer.writerows(hourly)
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="forecast_72h_{station.station_code}.csv"'},
        )

    def _summarize(subset: list[dict]) -> dict:
        if not subset:
            return {}
        return {
            "avg_aqi": round(sum(x["aqi"] or 0 for x in subset) / len(subset), 1),
            "peak_aqi": round(max(x["aqi"] or 0 for x in subset), 1),
            "avg_pm25": round(sum(x["pm25"] or 0 for x in subset) / len(subset), 1),
            "avg_pm10": round(sum(x["pm10"] or 0 for x in subset) / len(subset), 1),
            "avg_nox": round(sum(x["nox"] or 0 for x in subset) / len(subset), 1),
            "avg_o3": round(sum(x["o3"] or 0 for x in subset) / len(subset), 1),
            "min_pbl_m": round(min(x["pbl_height_m"] or 9999 for x in subset), 1),
            "avg_wind_ms": round(sum(x["wind_speed_ms"] or 0 for x in subset) / len(subset), 2),
        }

    # Include last 24h observations for side-by-side comparison
    obs_rows = list(
        reversed(
            db.scalars(
                select(AirQualityObservation)
                .where(AirQualityObservation.station_id == station.id)
                .order_by(desc(AirQualityObservation.observed_at))
                .limit(24)
            ).all()
        )
    )
    observed = [
        {
            "observed_at": o.observed_at.isoformat(),
            "pm25": o.pm25,
            "pm10": o.pm10,
            "nox": o.nox,
            "o3": o.o3,
            "aqi": o.aqi,
            "source": o.source,
        }
        for o in obs_rows
    ]

    return {
        "station": {
            "station_code": station.station_code,
            "name": station.name,
            "city": station.city,
            "agency": station.agency,
            "latitude": station.latitude,
            "longitude": station.longitude,
        },
        "run_id": latest.run_id,
        "issued_at": latest.issued_at.isoformat(),
        "model_name": latest.model_name,
        "model_version": latest.model_version,
        "coupling_mode": latest.coupling_mode,
        "segments": {
            "h0_24": _summarize([x for x in hourly if x["horizon_hour"] <= 24]),
            "h24_48": _summarize([x for x in hourly if 24 < x["horizon_hour"] <= 48]),
            "h48_72": _summarize([x for x in hourly if x["horizon_hour"] > 48]),
        },
        "observed_comparison": observed,
        "hourly": hourly,
    }


@router.get("/pollutants")
def get_pollutant_forecast(
    pollutant: str = Query(default="pm25"),
    station_code: str = Query(default="DL_ITO"),
    db: Session = Depends(get_db),
):
    key = pollutant.lower()
    if key not in {"pm25", "pm10", "nox", "o3", "aqi"}:
        raise HTTPException(status_code=400, detail="pollutant must be one of pm25, pm10, nox, o3, aqi")
    data = get_forecast_72h(station_code=station_code, format="json", db=db)
    series = [
        {
            "horizon_hour": row["horizon_hour"],
            "valid_at": row["valid_at"],
            "value": row.get(key),
            "lower": row.get(f"{key}_lower"),
            "upper": row.get(f"{key}_upper"),
        }
        for row in data["hourly"]
    ]
    return {
        "pollutant": key.upper(),
        "station": data["station"],
        "run_id": data["run_id"],
        "series": series,
    }


@router.post("/generate")
def trigger_forecast_generation(req: ForecastGenerateRequest):
    job_id = create_job("forecast")
    t = threading.Thread(target=_run_forecast_job, args=(job_id, req), daemon=True)
    t.start()
    return {
        "job_id": job_id,
        "status": "accepted",
        "message": "72-hour coupled forecast generation started in background.",
    }
