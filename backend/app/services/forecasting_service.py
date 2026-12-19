"""72-hour coupled weather–chemistry forecasting orchestrator."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.features import build_feature_frame
from app.ml.physics_constraints import enforce_pollutant_constraints
from app.ml.predict import load_latest_artifact, predict_horizon_blend
from app.models import (
    AirQualityObservation,
    CouplingState,
    MonitoringStation,
    PollutantForecast,
    SatelliteFireDetection,
    WeatherForecast,
    WeatherObservation,
)
from app.services.coupling_service import WeatherChemistryCoupler
from app.services.open_meteo_service import OpenMeteoService
from app.utils.aqi import compute_cpcb_aqi
from app.utils.meteorology import estimate_vertical_profile_and_inversion
from app.utils.stations_catalog import NCR_CLUSTER_ANCHORS

logger = logging.getLogger(__name__)


def _parse_utc(ts: str) -> datetime:
    cleaned = ts.replace("Z", "+00:00")
    if len(cleaned) == 16 and "T" in cleaned:
        cleaned += ":00+00:00"
    dt = datetime.fromisoformat(cleaned)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _to_ist_hour(dt: datetime) -> int:
    return ((dt.hour * 60 + dt.minute + 330) // 60) % 24


def generate_72h_forecast(
    db: Session,
    station_code: Optional[str] = None,
    enable_coupling: bool = True,
    max_iterations: Optional[int] = None,
) -> dict[str, Any]:
    """Generate and persist 72-hour hourly coupled forecasts across NCR stations."""
    settings = get_settings()
    om = OpenMeteoService()
    coupler = WeatherChemistryCoupler()
    artifact = load_latest_artifact()

    run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    issued_at = datetime.now(timezone.utc)
    now_utc = issued_at

    fire_count = db.query(SatelliteFireDetection).count()
    fire_proxy = min(1.0, fire_count / 200.0) if fire_count > 0 else 0.0

    stmt = select(MonitoringStation).where(MonitoringStation.is_active.is_(True))
    if station_code:
        stmt = stmt.where(MonitoringStation.station_code == station_code)
    stations = db.scalars(stmt).all()
    if not stations:
        raise RuntimeError("No active monitoring stations found in database.")

    by_city: dict[str, list[MonitoringStation]] = {}
    for s in stations:
        by_city.setdefault(s.city, []).append(s)

    total_rows = 0
    coupling_snapshots = 0

    for city, city_stations in by_city.items():
        lat, lon = NCR_CLUSTER_ANCHORS.get(city, (city_stations[0].latitude, city_stations[0].longitude))
        wx_json = om.fetch_weather_forecast(lat, lon, past_days=1, forecast_days=4)
        aq_json = om.fetch_air_quality(lat, lon, past_days=1, forecast_days=4)

        wx_h = wx_json.get("hourly", {})
        aq_h = aq_json.get("hourly", {})
        wx_times = wx_h.get("time", [])
        aq_times = aq_h.get("time", [])
        aq_map = {t: i for i, t in enumerate(aq_times)}

        # Pick starting index at or immediately after current UTC hour
        start_idx = 0
        for i, t in enumerate(wx_times):
            if _parse_utc(t) >= now_utc:
                start_idx = i
                break

        # Build latest observation feature row from DB for ML horizon blending
        rep = city_stations[0]
        recent_aq = list(
            reversed(
                db.scalars(
                    select(AirQualityObservation)
                    .where(AirQualityObservation.station_id == rep.id)
                    .order_by(desc(AirQualityObservation.observed_at))
                    .limit(36)
                ).all()
            )
        )
        recent_wx = db.scalars(
            select(WeatherObservation)
            .where(WeatherObservation.station_id == rep.id)
            .order_by(desc(WeatherObservation.observed_at))
            .limit(36)
        ).all()
        wx_by_ts = {
            (w.observed_at.astimezone(timezone.utc) if w.observed_at.tzinfo else w.observed_at).replace(minute=0, second=0, microsecond=0): w
            for w in recent_wx
        }

        feat_rows = []
        for obs in recent_aq:
            ts = (obs.observed_at.astimezone(timezone.utc) if obs.observed_at.tzinfo else obs.observed_at).replace(minute=0, second=0, microsecond=0)
            w = wx_by_ts.get(ts)
            feat_rows.append(
                {
                    "timestamp": ts.isoformat(),
                    "temperature_c": w.temperature_c if w else None,
                    "humidity_pct": w.relative_humidity_pct if w else None,
                    "surface_pressure_hpa": w.surface_pressure_hpa if w else None,
                    "precipitation_mm": w.precipitation_mm if w else 0.0,
                    "cloud_cover_pct": w.cloud_cover_pct if w else 20.0,
                    "wind_speed_ms": w.wind_speed_ms if w else 2.0,
                    "wind_direction_deg": w.wind_direction_deg if w else 300.0,
                    "solar_radiation_wm2": w.solar_radiation_wm2 if w else 0.0,
                    "aod_550": obs.aod_550,
                    "pm25": obs.pm25,
                    "pm10": obs.pm10,
                    "nox": obs.nox,
                    "o3": obs.o3,
                }
            )
        latest_df = build_feature_frame(feat_rows, latitude=lat, longitude=lon, fire_proxy=fire_proxy)
        latest_row = latest_df.tail(1) if not latest_df.empty else latest_df

        horizon_count = min(settings.forecast_horizon_hours, len(wx_times) - start_idx)
        for h_offset in range(horizon_count):
            wi = start_idx + h_offset
            t_str = wx_times[wi]
            ai = aq_map.get(t_str)
            valid_at = _parse_utc(t_str)
            horizon_hour = h_offset + 1

            t2m = wx_h.get("temperature_2m", [18.0])[wi]
            rh = wx_h.get("relative_humidity_2m", [60.0])[wi]
            ws = wx_h.get("wind_speed_10m", [2.0])[wi]
            wd = wx_h.get("wind_direction_10m", [300.0])[wi]
            sol = wx_h.get("shortwave_radiation", [0.0])[wi]
            precip = wx_h.get("precipitation", [0.0])[wi]
            cc = wx_h.get("cloud_cover", [20.0])[wi]
            pbl = wx_h.get("boundary_layer_height", [None])[wi]
            psfc = wx_h.get("surface_pressure", [988.0])[wi]
            t1000 = wx_h.get("temperature_1000hPa", [None])[wi]
            t950 = wx_h.get("temperature_950hPa", [None])[wi]
            t925 = wx_h.get("temperature_925hPa", [None])[wi]
            t850 = wx_h.get("temperature_850hPa", [None])[wi]

            inv_diag = estimate_vertical_profile_and_inversion(
                surface_temp_c=float(t2m if t2m is not None else 18.0),
                temp_1000hpa_c=t1000,
                temp_950hpa_c=t950,
                temp_925hpa_c=t925,
                temp_850hpa_c=t850,
                solar_wm2=sol,
                wind_speed_ms=ws,
                humidity_pct=rh,
                cloud_cover_pct=cc,
                observed_pbl_m=pbl,
                hour_ist=_to_ist_hour(valid_at),
                surface_pressure_hpa=psfc,
            )

            if ai is not None:
                raw_pm25 = float(aq_h.get("pm2_5", [50.0])[ai] or 50.0)
                raw_pm10 = float(aq_h.get("pm10", [90.0])[ai] or max(raw_pm25 * 1.6, 50.0))
                raw_no2 = float(aq_h.get("nitrogen_dioxide", [28.0])[ai] or 28.0)
                raw_o3 = float(aq_h.get("ozone", [35.0])[ai] or 35.0)
                raw_aod = aq_h.get("aerosol_optical_depth", [None])[ai]
            else:
                raw_pm25, raw_pm10, raw_no2, raw_o3, raw_aod = 55.0, 95.0, 28.0, 35.0, None

            cams_base = {
                "pm25": raw_pm25,
                "pm10": max(raw_pm25, raw_pm10),
                "nox": round(raw_no2 * 1.45, 2),
                "o3": raw_o3,
            }

            blended, hw, model_name, model_version = predict_horizon_blend(
                artifact=artifact,
                latest_feature_row=latest_row,
                cams_base=cams_base,
                horizon_hour=horizon_hour,
            )

            met_state = {
                "temperature_c": t2m,
                "relative_humidity_pct": rh,
                "wind_speed_ms": ws,
                "wind_direction_deg": wd,
                "solar_radiation_wm2": sol,
                "precipitation_mm": precip,
                "cloud_cover_pct": cc,
                "pbl_height_m": inv_diag["pbl_height_m"],
                "inversion_strength_c_per_100m": inv_diag["inversion_strength_c_per_100m"],
            }
            chem_state = {
                **blended,
                "aod_550": raw_aod,
            }

            if enable_coupling:
                c_res = coupler.couple_hour(
                    met_state=met_state,
                    chem_state=chem_state,
                    hour_ist=_to_ist_hour(valid_at),
                    max_iterations=max_iterations,
                )
                c = c_res["coupled"]
                d = c_res["deltas"]
                coupling_mode = c_res["coupling_mode"]
                pm25_f, pm10_f, nox_f, o3_f = enforce_pollutant_constraints(c["pm25"], c["pm10"], c["nox"], c["o3"])
                t_f = c["temperature_c"]
                sol_f = c["solar_radiation_wm2"]
                pbl_f = c["pbl_height_m"]
                inv_f = c["inversion_strength_c_per_100m"]
                stab_f = c["stability_class"]
            else:
                c_res = None
                d = {
                    "delta_pm25_ugm3": 0.0,
                    "delta_pbl_height_m": 0.0,
                    "delta_solar_wm2": 0.0,
                    "delta_surface_temp_c": 0.0,
                }
                coupling_mode = "uncoupled"
                pm25_f, pm10_f, nox_f, o3_f = enforce_pollutant_constraints(
                    blended["pm25"], blended["pm10"], blended["nox"], blended["o3"]
                )
                t_f = float(t2m or 18.0)
                sol_f = float(sol or 0.0)
                pbl_f = inv_diag["pbl_height_m"]
                inv_f = inv_diag["inversion_strength_c_per_100m"]
                stab_f = inv_diag["stability_class"]

            pm25_lo, pm25_hi = max(1.0, round(pm25_f - hw["pm25"], 2)), round(pm25_f + hw["pm25"], 2)
            pm10_lo, pm10_hi = max(pm25_lo, round(pm10_f - hw["pm10"], 2)), round(pm10_f + hw["pm10"], 2)
            nox_lo, nox_hi = max(1.0, round(nox_f - hw["nox"], 2)), round(nox_f + hw["nox"], 2)
            o3_lo, o3_hi = max(1.0, round(o3_f - hw["o3"], 2)), round(o3_f + hw["o3"], 2)

            aqi_val, aqi_cat, _ = compute_cpcb_aqi(pm25=pm25_f, pm10=pm10_f, no2=nox_f / 1.45, o3=o3_f)
            aqi_lo, _, _ = compute_cpcb_aqi(pm25=pm25_lo, pm10=pm10_lo, no2=nox_lo / 1.45, o3=o3_lo)
            aqi_hi, _, _ = compute_cpcb_aqi(pm25=pm25_hi, pm10=pm10_hi, no2=nox_hi / 1.45, o3=o3_hi)

            # Save coupling diagnostics for the city anchor station
            if c_res is not None:
                db.add(
                    CouplingState(
                        run_id=run_id,
                        station_id=rep.id,
                        valid_at=valid_at,
                        iteration_count=c_res["iterations"],
                        converged=c_res["converged"],
                        coupling_mode=coupling_mode,
                        delta_solar_wm2=d["delta_solar_wm2"],
                        delta_surface_temp_c=d["delta_surface_temp_c"],
                        delta_inversion_strength=d["delta_inversion_strength"],
                        delta_pbl_height_m=d["delta_pbl_height_m"],
                        delta_pm25_ugm3=d["delta_pm25_ugm3"],
                        delta_o3_ugm3=d["delta_o3_ugm3"],
                        feedback_gain=d["feedback_gain"],
                        assumptions_json=c_res["assumptions"],
                    )
                )
                coupling_snapshots += 1

            for st in city_stations:
                # Apply tiny deterministic station-type micro-scale variance label only? NO — keep exact grid
                # value so we don't invent unmeasured spatial differences; document grid-level resolution clearly.
                db.add(
                    WeatherForecast(
                        run_id=run_id,
                        station_id=st.id,
                        issued_at=issued_at,
                        valid_at=valid_at,
                        horizon_hour=horizon_hour,
                        temperature_c=round(t_f, 2),
                        relative_humidity_pct=round(float(rh or 60.0), 1),
                        wind_speed_ms=round(float(ws or 2.0), 2),
                        wind_direction_deg=round(float(wd or 300.0), 1),
                        solar_radiation_wm2=round(sol_f, 1),
                        pbl_height_m=round(pbl_f, 1),
                        inversion_strength_c_per_100m=round(inv_f, 3),
                        stability_class=stab_f,
                        source="open_meteo_nwp_coupled" if enable_coupling else "open_meteo_nwp",
                        is_coupled_adjusted=enable_coupling,
                    )
                )
                db.add(
                    PollutantForecast(
                        run_id=run_id,
                        station_id=st.id,
                        issued_at=issued_at,
                        valid_at=valid_at,
                        horizon_hour=horizon_hour,
                        pm25=pm25_f,
                        pm25_lower=pm25_lo,
                        pm25_upper=pm25_hi,
                        pm10=pm10_f,
                        pm10_lower=pm10_lo,
                        pm10_upper=pm10_hi,
                        nox=nox_f,
                        nox_lower=nox_lo,
                        nox_upper=nox_hi,
                        o3=o3_f,
                        o3_lower=o3_lo,
                        o3_upper=o3_hi,
                        aqi=aqi_val,
                        aqi_lower=aqi_lo,
                        aqi_upper=aqi_hi,
                        aqi_category=aqi_cat,
                        temperature_c=round(t_f, 2),
                        humidity_pct=round(float(rh or 60.0), 1),
                        wind_speed_ms=round(float(ws or 2.0), 2),
                        wind_direction_deg=round(float(wd or 300.0), 1),
                        solar_radiation_wm2=round(sol_f, 1),
                        pbl_height_m=round(pbl_f, 1),
                        inversion_strength_c_per_100m=round(inv_f, 3),
                        model_name=model_name,
                        model_version=model_version,
                        coupling_mode=coupling_mode,
                        coupling_delta_pm25=d["delta_pm25_ugm3"],
                        coupling_delta_pbl_m=d["delta_pbl_height_m"],
                        coupling_delta_solar_wm2=d["delta_solar_wm2"],
                        coupling_delta_temp_c=d["delta_surface_temp_c"],
                    )
                )
                total_rows += 1
        db.commit()

    return {
        "run_id": run_id,
        "issued_at": issued_at.isoformat(),
        "stations_processed": len(stations),
        "forecast_rows_saved": total_rows,
        "coupling_snapshots": coupling_snapshots,
        "coupling_enabled": enable_coupling,
        "model_version": str(artifact.get("version", "nwp-live")) if artifact else "nwp-live",
        "model_architecture": str(artifact.get("architecture", "CAMS_NWP_Uncalibrated")) if artifact else "CAMS_NWP_Uncalibrated",
    }
