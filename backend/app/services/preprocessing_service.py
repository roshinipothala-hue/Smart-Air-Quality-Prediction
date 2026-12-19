"""Data ingestion, QC, timezone normalization, and database persistence."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    AirQualityObservation,
    DataSourceStatus,
    InversionObservation,
    MonitoringStation,
    SatelliteFireDetection,
    WeatherObservation,
)
from app.services.cpcb_service import CPCBService
from app.services.imd_service import IMDService
from app.services.open_meteo_service import OpenMeteoService
from app.services.satellite_service import SatelliteService
from app.services.wrf_chem_service import WRFChemService
from app.utils.aqi import compute_cpcb_aqi
from app.utils.meteorology import estimate_vertical_profile_and_inversion
from app.utils.stations_catalog import DELHI_NCR_STATIONS, NCR_CLUSTER_ANCHORS

logger = logging.getLogger(__name__)


def _parse_utc(ts_str: str) -> datetime:
    cleaned = ts_str.replace("Z", "+00:00")
    if len(cleaned) == 16 and "T" in cleaned:
        cleaned += ":00+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_ist_hour(dt: datetime) -> int:
    # IST = UTC + 5:30
    total_minutes = dt.hour * 60 + dt.minute + 330
    return (total_minutes // 60) % 24


def seed_stations(db: Session) -> int:
    existing_codes = set(db.scalars(select(MonitoringStation.station_code)).all())
    added = 0
    for item in DELHI_NCR_STATIONS:
        if item["station_code"] in existing_codes:
            continue
        db.add(MonitoringStation(**item, is_active=True, metadata_json={"verified_coords": True}))
        added += 1
    if added:
        db.commit()
    return added


def init_data_source_statuses(db: Session) -> None:
    settings = get_settings()
    wrf = WRFChemService().status()
    defaults = [
        {
            "source_key": "open_meteo_weather",
            "display_name": "Open-Meteo Weather & Pressure Levels",
            "category": "Meteorology",
            "status": "pending",
            "is_configured": True,
            "config_hint": "No API key required (free for research/non-commercial use).",
            "attribution": "Weather data by Open-Meteo.com (CC BY 4.0).",
        },
        {
            "source_key": "open_meteo_aq",
            "display_name": "Open-Meteo / CAMS Air Quality",
            "category": "Air Quality",
            "status": "pending",
            "is_configured": True,
            "config_hint": "No API key required. Provides gridded CAMS reanalysis/forecast.",
            "attribution": "Copernicus Atmosphere Monitoring Service (CAMS) via Open-Meteo.",
        },
        {
            "source_key": "cpcb_api",
            "display_name": "CPCB CAAQMS (data.gov.in)",
            "category": "Air Quality",
            "status": "connected" if settings.cpcb_api_key else "not_configured",
            "is_configured": bool(settings.cpcb_api_key),
            "error_message": None if settings.cpcb_api_key else "Set CPCB_API_KEY in .env (free registration at data.gov.in).",
            "config_hint": "CPCB_API_KEY & CPCB_RESOURCE_ID",
            "attribution": "Central Pollution Control Board (CPCB), MoEFCC, India.",
        },
        {
            "source_key": "nasa_firms_viirs",
            "display_name": "NASA FIRMS VIIRS Active Fires",
            "category": "Satellite",
            "status": "connected" if settings.nasa_firms_map_key else "not_configured",
            "is_configured": bool(settings.nasa_firms_map_key),
            "error_message": None if settings.nasa_firms_map_key else "Set NASA_FIRMS_MAP_KEY in .env for live active fire detections.",
            "config_hint": "NASA_FIRMS_MAP_KEY (free at firms.modaps.eosdis.nasa.gov)",
            "attribution": "NASA FIRMS / VIIRS SNPP & NOAA-20 Active Fire Product.",
        },
        {
            "source_key": "imd_weather",
            "display_name": "IMD Surface & Upper-Air Feed",
            "category": "Meteorology",
            "status": "not_configured" if not settings.imd_api_url else "pending",
            "is_configured": bool(settings.imd_api_url),
            "error_message": None if settings.imd_api_url else "Set IMD_API_URL (and optional IMD_API_KEY) for institutional IMD ingestion.",
            "config_hint": "IMD_API_URL, IMD_API_KEY",
            "attribution": "India Meteorological Department (IMD).",
        },
        {
            "source_key": "sentinel5p_modis",
            "display_name": "NASA MODIS AOD / Sentinel-5P",
            "category": "Satellite",
            "status": "not_configured" if not (settings.earthdata_token or settings.copernicus_client_id) else "pending",
            "is_configured": bool(settings.earthdata_token or settings.copernicus_client_id),
            "error_message": None if (settings.earthdata_token or settings.copernicus_client_id) else "Set EARTHDATA_TOKEN or COPERNICUS_CLIENT_ID/SECRET. Using CAMS AOD fallback where available.",
            "config_hint": "EARTHDATA_TOKEN, COPERNICUS_CLIENT_ID, COPERNICUS_CLIENT_SECRET",
            "attribution": "NASA MODIS / ESA Copernicus Sentinel-5P.",
        },
        {
            "source_key": "era5_reanalysis",
            "display_name": "ERA5 Historical Reanalysis (CDS)",
            "category": "Reanalysis",
            "status": "not_configured" if not settings.cdsapi_key else "pending",
            "is_configured": bool(settings.cdsapi_key),
            "error_message": None if settings.cdsapi_key else "Set CDSAPI_KEY for ERA5 NetCDF downloads. Using Open-Meteo Archive for ML training.",
            "config_hint": "CDSAPI_URL, CDSAPI_KEY",
            "attribution": "ECMWF / Copernicus Climate Change Service (ERA5).",
        },
        {
            "source_key": "wrf_chem",
            "display_name": "WRF-Chem Coupled Simulation",
            "category": "Atmospheric Model",
            "status": wrf.get("status", "not_configured"),
            "is_configured": bool(settings.wrf_chem_enabled and settings.wrf_chem_output_path),
            "error_message": wrf.get("reason"),
            "config_hint": "WRF_CHEM_ENABLED=true, WRF_CHEM_OUTPUT_PATH=/path/to/wrfout_d01",
            "attribution": "WRF-Chem Community Atmospheric Model.",
        },
    ]
    for item in defaults:
        existing = db.get(DataSourceStatus, item["source_key"])
        if existing is None:
            db.add(DataSourceStatus(**item))
        else:
            existing.is_configured = item["is_configured"]
            existing.config_hint = item["config_hint"]
            if item["source_key"] == "wrf_chem":
                existing.status = item["status"]
                existing.error_message = item["error_message"]
    db.commit()


def _update_source_status(
    db: Session,
    key: str,
    status: str,
    records: int = 0,
    error: Optional[str] = None,
) -> None:
    now = datetime.now(timezone.utc)
    rec = db.get(DataSourceStatus, key)
    if rec is None:
        return
    rec.last_attempt_at = now
    rec.status = status
    if status == "connected":
        rec.last_success_at = now
        rec.records_fetched = records
        rec.error_message = None
    else:
        rec.error_message = error
    db.commit()


def ingest_live_data(db: Session) -> dict[str, Any]:
    """Fetch real observations from configured APIs and persist to DB."""
    settings = get_settings()
    summary: dict[str, Any] = {"weather_records": 0, "aq_records": 0, "inversion_records": 0, "fires": 0, "errors": []}
    if not settings.enable_live_fetch:
        summary["skipped"] = "ENABLE_LIVE_FETCH is false"
        return summary

    seed_stations(db)
    init_data_source_statuses(db)

    stations = db.scalars(select(MonitoringStation).where(MonitoringStation.is_active.is_(True))).all()
    stations_by_city: dict[str, list[MonitoringStation]] = {}
    for st in stations:
        stations_by_city.setdefault(st.city, []).append(st)

    om = OpenMeteoService()
    now_utc = datetime.now(timezone.utc)
    wx_total = 0
    aq_total = 0
    inv_total = 0

    for city, (lat, lon) in NCR_CLUSTER_ANCHORS.items():
        city_stations = stations_by_city.get(city, [])
        if not city_stations:
            continue

        # 1) Fetch Open-Meteo Weather (surface + pressure levels)
        try:
            wx_json = om.fetch_weather_forecast(lat, lon, past_days=1, forecast_days=3)
            wx_h = wx_json.get("hourly", {})
            wx_times = wx_h.get("time", [])
            # Find index closest to current hour UTC
            best_idx = 0
            best_diff = float("inf")
            for idx, t in enumerate(wx_times):
                dt = _parse_utc(t)
                diff = abs((dt - now_utc).total_seconds())
                if diff < best_diff:
                    best_diff = diff
                    best_idx = idx

            # Keep last 24h up to current hour for observation history
            obs_indices = [i for i in range(max(0, best_idx - 24), best_idx + 1)]
            # Avoid duplicate inserts for same (station_id, observed_at)
            rep_station = city_stations[0]
            existing_wx_ts = set(
                db.scalars(
                    select(WeatherObservation.observed_at).where(WeatherObservation.station_id == rep_station.id)
                ).all()
            )
            existing_wx_iso = {d.astimezone(timezone.utc).replace(tzinfo=None).isoformat() if d.tzinfo else d.isoformat() for d in existing_wx_ts}

            for i in obs_indices:
                dt = _parse_utc(wx_times[i])
                key_iso = dt.replace(tzinfo=None).isoformat()
                t2m = wx_h.get("temperature_2m", [None])[i]
                if t2m is None:
                    continue
                pbl = wx_h.get("boundary_layer_height", [None])[i]
                sol = wx_h.get("shortwave_radiation", [None])[i]
                ws = wx_h.get("wind_speed_10m", [None])[i]
                wd = wx_h.get("wind_direction_10m", [None])[i]
                rh = wx_h.get("relative_humidity_2m", [None])[i]
                cc = wx_h.get("cloud_cover", [None])[i]
                psfc = wx_h.get("surface_pressure", [None])[i]
                t1000 = wx_h.get("temperature_1000hPa", [None])[i]
                t950 = wx_h.get("temperature_950hPa", [None])[i]
                t925 = wx_h.get("temperature_925hPa", [None])[i]
                t850 = wx_h.get("temperature_850hPa", [None])[i]

                inv_diag = estimate_vertical_profile_and_inversion(
                    surface_temp_c=float(t2m),
                    temp_1000hpa_c=t1000,
                    temp_950hpa_c=t950,
                    temp_925hpa_c=t925,
                    temp_850hpa_c=t850,
                    solar_wm2=sol,
                    wind_speed_ms=ws,
                    humidity_pct=rh,
                    cloud_cover_pct=cc,
                    observed_pbl_m=pbl,
                    hour_ist=_to_ist_hour(dt),
                    surface_pressure_hpa=psfc,
                )

                if key_iso not in existing_wx_iso:
                    for st in city_stations:
                        db.add(
                            WeatherObservation(
                                station_id=st.id,
                                observed_at=dt,
                                temperature_c=t2m,
                                temp_1000hpa_c=t1000,
                                temp_950hpa_c=t950,
                                temp_925hpa_c=t925,
                                temp_850hpa_c=t850,
                                relative_humidity_pct=rh,
                                wind_speed_ms=ws,
                                wind_direction_deg=wd,
                                wind_speed_80m_ms=wx_h.get("wind_speed_80m", [None])[i],
                                wind_direction_80m_deg=wx_h.get("wind_direction_80m", [None])[i],
                                solar_radiation_wm2=sol,
                                direct_radiation_wm2=wx_h.get("direct_radiation", [None])[i],
                                surface_pressure_hpa=psfc,
                                precipitation_mm=wx_h.get("precipitation", [None])[i],
                                cloud_cover_pct=cc,
                                pbl_height_m=inv_diag["pbl_height_m"],
                                inversion_strength_c_per_100m=inv_diag["inversion_strength_c_per_100m"],
                                inversion_layer_height_m=inv_diag["inversion_top_m"],
                                stability_class=inv_diag["stability_class"],
                                source="open_meteo_nwp",
                                is_estimated=(pbl is None),
                            )
                        )
                        wx_total += 1

                    # Store inversion observation for primary station in each city
                    db.add(
                        InversionObservation(
                            station_id=rep_station.id,
                            observed_at=dt,
                            surface_temp_c=inv_diag["surface_temp_c"],
                            inversion_top_temp_c=inv_diag["inversion_top_temp_c"],
                            inversion_base_m=inv_diag["inversion_base_m"],
                            inversion_top_m=inv_diag["inversion_top_m"],
                            inversion_strength_c_per_100m=inv_diag["inversion_strength_c_per_100m"],
                            pbl_height_m=inv_diag["pbl_height_m"],
                            classification=inv_diag["classification"],
                            stability_class=inv_diag["stability_class"],
                            richardson_bulk=inv_diag["richardson_bulk"],
                            wind_speed_ms=inv_diag["wind_speed_ms"],
                            accumulation_index=inv_diag["accumulation_index"],
                            profile_json=inv_diag["profile"],
                            source=inv_diag["profile_source"],
                            is_estimated=True,
                        )
                    )
                    inv_total += 1
            db.commit()
        except Exception as exc:
            msg = f"Open-Meteo weather ({city}): {exc}"
            logger.warning(msg)
            summary["errors"].append(msg)

        # 2) Fetch Open-Meteo Air Quality (CAMS)
        try:
            aq_json = om.fetch_air_quality(lat, lon, past_days=1, forecast_days=3)
            aq_h = aq_json.get("hourly", {})
            aq_times = aq_h.get("time", [])
            best_idx = 0
            best_diff = float("inf")
            for idx, t in enumerate(aq_times):
                dt = _parse_utc(t)
                diff = abs((dt - now_utc).total_seconds())
                if diff < best_diff:
                    best_diff = diff
                    best_idx = idx

            rep_station = city_stations[0]
            existing_aq_ts = set(
                db.scalars(
                    select(AirQualityObservation.observed_at).where(AirQualityObservation.station_id == rep_station.id)
                ).all()
            )
            existing_aq_iso = {d.astimezone(timezone.utc).replace(tzinfo=None).isoformat() if d.tzinfo else d.isoformat() for d in existing_aq_ts}

            for i in range(max(0, best_idx - 24), best_idx + 1):
                dt = _parse_utc(aq_times[i])
                key_iso = dt.replace(tzinfo=None).isoformat()
                if key_iso in existing_aq_iso:
                    continue
                pm25 = aq_h.get("pm2_5", [None])[i]
                pm10 = aq_h.get("pm10", [None])[i]
                no2 = aq_h.get("nitrogen_dioxide", [None])[i]
                o3 = aq_h.get("ozone", [None])[i]
                so2 = aq_h.get("sulphur_dioxide", [None])[i]
                co_ug = aq_h.get("carbon_monoxide", [None])[i]
                aod = aq_h.get("aerosol_optical_depth", [None])[i]
                if pm25 is None and pm10 is None:
                    continue
                co_mg = round(co_ug / 1000.0, 3) if co_ug is not None else None
                nox = round(no2 * 1.45, 2) if no2 is not None else None
                aqi_val, aqi_cat, dominant = compute_cpcb_aqi(
                    pm25=pm25, pm10=pm10, no2=no2, o3=o3, so2=so2, co_mg_m3=co_mg
                )
                for st in city_stations:
                    db.add(
                        AirQualityObservation(
                            station_id=st.id,
                            observed_at=dt,
                            pm25=pm25,
                            pm10=pm10,
                            no2=no2,
                            nox=nox,
                            o3=o3,
                            so2=so2,
                            co=co_mg,
                            aod_550=aod,
                            aqi=aqi_val,
                            aqi_category=aqi_cat,
                            dominant_pollutant=dominant,
                            source="open_meteo_cams",
                            quality_flag="cams_gridded",
                            is_estimated=False,
                            units_json={"pm25": "µg/m³", "pm10": "µg/m³", "no2": "µg/m³", "nox": "µg/m³ (est. 1.45×NO2)", "o3": "µg/m³", "co": "mg/m³"},
                        )
                    )
                    aq_total += 1
            db.commit()
        except Exception as exc:
            msg = f"Open-Meteo AQ ({city}): {exc}"
            logger.warning(msg)
            summary["errors"].append(msg)

    _update_source_status(
        db,
        "open_meteo_weather",
        "connected" if wx_total > 0 or not summary["errors"] else "error",
        records=wx_total,
        error="; ".join(e for e in summary["errors"] if "weather" in e) or None,
    )
    _update_source_status(
        db,
        "open_meteo_aq",
        "connected" if aq_total > 0 or not summary["errors"] else "error",
        records=aq_total,
        error="; ".join(e for e in summary["errors"] if "AQ" in e) or None,
    )

    # 3) Optional CPCB real station ingestion
    cpcb = CPCBService()
    if cpcb.is_configured:
        cpcb_res = cpcb.fetch_delhi_ncr_latest()
        _update_source_status(
            db,
            "cpcb_api",
            cpcb_res["status"],
            records=len(cpcb_res.get("records", [])),
            error=cpcb_res.get("error"),
        )
        summary["cpcb_records"] = len(cpcb_res.get("records", []))

    # 4) Optional NASA FIRMS VIIRS active fires
    sat = SatelliteService()
    if sat.firms_configured:
        firms_res = sat.fetch_active_fires(day_range=2)
        fires = firms_res.get("fires", [])
        if fires:
            for f in fires:
                db.add(
                    SatelliteFireDetection(
                        source=f["source"],
                        latitude=f["latitude"],
                        longitude=f["longitude"],
                        brightness=f["brightness"],
                        frp_mw=f["frp_mw"],
                        confidence=f["confidence"],
                        acq_datetime=_parse_utc(f["acq_datetime"]),
                        satellite=f["satellite"],
                        daynight=f["daynight"],
                        distance_to_delhi_km=f["distance_to_delhi_km"],
                        bearing_to_delhi_deg=f["bearing_to_delhi_deg"],
                        state_region=f["state_region"],
                    )
                )
            db.commit()
            summary["fires"] = len(fires)
        _update_source_status(
            db,
            "nasa_firms_viirs",
            firms_res["status"],
            records=len(fires),
            error=firms_res.get("error"),
        )

    # 5) Optional IMD health check
    imd = IMDService()
    if imd.is_configured:
        imd_res = imd.fetch_status()
        _update_source_status(db, "imd_weather", imd_res["status"], error=imd_res.get("error"))

    summary["weather_records"] = wx_total
    summary["aq_records"] = aq_total
    summary["inversion_records"] = inv_total
    return summary
