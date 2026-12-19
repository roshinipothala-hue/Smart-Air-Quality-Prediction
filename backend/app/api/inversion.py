from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import InversionObservation, MonitoringStation, WeatherObservation
from app.utils.meteorology import classify_inversion

router = APIRouter(prefix="/api/inversion", tags=["inversion"])


@router.get("/current")
def get_inversion_current(
    city: str | None = Query(default="Delhi"),
    weak_threshold: float | None = Query(default=None),
    moderate_threshold: float | None = Query(default=None),
    strong_threshold: float | None = Query(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    wt = settings.inversion_weak_threshold_c_per_100m if weak_threshold is None else weak_threshold
    mt = settings.inversion_moderate_threshold_c_per_100m if moderate_threshold is None else moderate_threshold
    st = settings.inversion_strong_threshold_c_per_100m if strong_threshold is None else strong_threshold

    inv = None
    station = None
    if city:
        station = db.scalars(select(MonitoringStation).where(MonitoringStation.city == city).limit(1)).first()
        if station:
            inv = db.scalars(
                select(InversionObservation)
                .where(InversionObservation.station_id == station.id)
                .order_by(desc(InversionObservation.observed_at))
                .limit(1)
            ).first()
    if inv is None:
        inv = db.scalars(
            select(InversionObservation).order_by(desc(InversionObservation.observed_at)).limit(1)
        ).first()
        if inv:
            station = db.get(MonitoringStation, inv.station_id)

    if inv is None:
        return {"status": "empty", "data": None}

    wx = db.scalars(
        select(WeatherObservation)
        .where(WeatherObservation.station_id == inv.station_id)
        .order_by(desc(WeatherObservation.observed_at))
        .limit(1)
    ).first()

    reclass = classify_inversion(
        inv.inversion_strength_c_per_100m or 0.0,
        weak_thresh=wt,
        mod_thresh=mt,
        strong_thresh=st,
    )

    return {
        "station": {
            "station_code": station.station_code if station else "DL_ITO",
            "name": station.name if station else "Delhi",
            "city": station.city if station else "Delhi",
        },
        "observed_at": inv.observed_at.isoformat(),
        "surface_temp_c": inv.surface_temp_c,
        "inversion_top_temp_c": inv.inversion_top_temp_c,
        "inversion_base_m": inv.inversion_base_m,
        "inversion_top_m": inv.inversion_top_m,
        "inversion_strength_c_per_100m": inv.inversion_strength_c_per_100m,
        "pbl_height_m": inv.pbl_height_m,
        "classification": reclass,
        "stability_class": inv.stability_class,
        "richardson_bulk": inv.richardson_bulk,
        "wind_speed_ms": inv.wind_speed_ms,
        "wind_direction_deg": wx.wind_direction_deg if wx else None,
        "accumulation_index": inv.accumulation_index,
        "profile": inv.profile_json,
        "source": inv.source,
        "is_estimated": inv.is_estimated,
        "thresholds": {
            "weak_c_per_100m": wt,
            "moderate_c_per_100m": mt,
            "strong_c_per_100m": st,
            "documentation": "Lapse rate dT/dz (°C per 100 m) in lowest 900 m AGL. Positive values indicate temperature increasing with height (inversion).",
        },
        "measurement_note": (
            "Vertical atmospheric levels incorporate NWP pressure-level temperatures (950/925/850 hPa) "
            "when available and parameterized near-surface interpolation; they are NOT direct radiosonde soundings."
        ),
    }


@router.get("/history")
def get_inversion_history(
    city: str = Query(default="Delhi"),
    limit: int = Query(default=48, ge=1, le=200),
    db: Session = Depends(get_db),
):
    station = db.scalars(select(MonitoringStation).where(MonitoringStation.city == city).limit(1)).first()
    stmt = select(InversionObservation).order_by(desc(InversionObservation.observed_at)).limit(limit)
    if station:
        stmt = stmt.where(InversionObservation.station_id == station.id)
    rows = list(reversed(db.scalars(stmt).all()))
    return {
        "city": city,
        "count": len(rows),
        "history": [
            {
                "observed_at": r.observed_at.isoformat(),
                "surface_temp_c": r.surface_temp_c,
                "inversion_strength_c_per_100m": r.inversion_strength_c_per_100m,
                "inversion_top_m": r.inversion_top_m,
                "pbl_height_m": r.pbl_height_m,
                "classification": r.classification,
                "stability_class": r.stability_class,
                "accumulation_index": r.accumulation_index,
                "wind_speed_ms": r.wind_speed_ms,
                "is_estimated": r.is_estimated,
            }
            for r in rows
        ],
    }
