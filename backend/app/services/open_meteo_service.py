"""Open-Meteo real-time & historical weather + air quality adapter.

Requires NO API key. Provides:
- Live hourly surface meteorology + pressure-level temperatures (950/925/850 hPa)
  + boundary layer height (when supplied by model grid)
- Live hourly air quality (PM2.5, PM10, NO2, O3, SO2, CO, AOD)
- Historical hourly weather & air-quality series for chronological ML training
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class OpenMeteoService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.timeout = httpx.Timeout(20.0, connect=10.0)

    def _get_json(self, url: str, params: dict[str, Any], retries: int = 2) -> dict[str, Any]:
        last_exc: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.get(url, params=params)
                    resp.raise_for_status()
                    return resp.json()
            except Exception as exc:
                last_exc = exc
                logger.warning("Open-Meteo request failed (attempt %d/%d): %s", attempt + 1, retries + 1, exc)
        raise RuntimeError(f"Open-Meteo request failed after {retries + 1} attempts: {last_exc}")

    def fetch_weather_forecast(
        self,
        latitude: float,
        longitude: float,
        past_days: int = 2,
        forecast_days: int = 4,
    ) -> dict[str, Any]:
        """Fetch hourly surface + pressure-level meteorology."""
        params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "surface_pressure",
                    "precipitation",
                    "cloud_cover",
                    "wind_speed_10m",
                    "wind_direction_10m",
                    "wind_speed_80m",
                    "wind_direction_80m",
                    "shortwave_radiation",
                    "direct_radiation",
                    "boundary_layer_height",
                    "temperature_1000hPa",
                    "temperature_950hPa",
                    "temperature_925hPa",
                    "temperature_850hPa",
                ]
            ),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
            "past_days": past_days,
            "forecast_days": forecast_days,
        }
        return self._get_json(self.settings.open_meteo_weather_url, params)

    def fetch_air_quality(
        self,
        latitude: float,
        longitude: float,
        past_days: int = 2,
        forecast_days: int = 4,
    ) -> dict[str, Any]:
        """Fetch hourly chemical concentrations (CAMS-based via Open-Meteo)."""
        params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "hourly": ",".join(
                [
                    "pm10",
                    "pm2_5",
                    "nitrogen_dioxide",
                    "ozone",
                    "sulphur_dioxide",
                    "carbon_monoxide",
                    "aerosol_optical_depth",
                    "dust",
                ]
            ),
            "timezone": "UTC",
            "past_days": past_days,
            "forecast_days": forecast_days,
        }
        return self._get_json(self.settings.open_meteo_aq_url, params)

    def fetch_historical_training_data(
        self,
        latitude: float,
        longitude: float,
        days: int = 45,
    ) -> list[dict[str, Any]]:
        """Fetch aligned historical hourly weather + air-quality records for ML training."""
        end_dt = datetime.now(timezone.utc).date() - timedelta(days=1)
        start_dt = end_dt - timedelta(days=max(7, days))

        wx_params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "start_date": start_dt.isoformat(),
            "end_date": end_dt.isoformat(),
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "surface_pressure",
                    "precipitation",
                    "cloud_cover",
                    "wind_speed_10m",
                    "wind_direction_10m",
                    "shortwave_radiation",
                ]
            ),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        }
        aq_params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "start_date": start_dt.isoformat(),
            "end_date": end_dt.isoformat(),
            "hourly": ",".join(
                [
                    "pm10",
                    "pm2_5",
                    "nitrogen_dioxide",
                    "ozone",
                    "sulphur_dioxide",
                    "carbon_monoxide",
                    "aerosol_optical_depth",
                ]
            ),
            "timezone": "UTC",
        }

        wx = self._get_json(self.settings.open_meteo_archive_url, wx_params)
        aq = self._get_json(self.settings.open_meteo_aq_url, aq_params)

        wx_h = wx.get("hourly", {})
        aq_h = aq.get("hourly", {})
        wx_times = wx_h.get("time", [])
        aq_times = aq_h.get("time", [])

        wx_map = {t: i for i, t in enumerate(wx_times)}
        aq_map = {t: i for i, t in enumerate(aq_times)}

        common_times = sorted(set(wx_map.keys()) & set(aq_map.keys()))
        rows: list[dict[str, Any]] = []
        for t in common_times:
            wi = wx_map[t]
            ai = aq_map[t]
            no2 = aq_h.get("nitrogen_dioxide", [None])[ai]
            co_ug = aq_h.get("carbon_monoxide", [None])[ai]
            rows.append(
                {
                    "timestamp": t + ":00+00:00" if len(t) == 16 else t,
                    "temperature_c": wx_h.get("temperature_2m", [None])[wi],
                    "humidity_pct": wx_h.get("relative_humidity_2m", [None])[wi],
                    "surface_pressure_hpa": wx_h.get("surface_pressure", [None])[wi],
                    "precipitation_mm": wx_h.get("precipitation", [None])[wi],
                    "cloud_cover_pct": wx_h.get("cloud_cover", [None])[wi],
                    "wind_speed_ms": wx_h.get("wind_speed_10m", [None])[wi],
                    "wind_direction_deg": wx_h.get("wind_direction_10m", [None])[wi],
                    "solar_radiation_wm2": wx_h.get("shortwave_radiation", [None])[wi],
                    "pm25": aq_h.get("pm2_5", [None])[ai],
                    "pm10": aq_h.get("pm10", [None])[ai],
                    "no2": no2,
                    "nox": round(no2 * 1.45, 2) if no2 is not None else None,  # Estimated NOx/NO2 ratio where NO is absent
                    "o3": aq_h.get("ozone", [None])[ai],
                    "so2": aq_h.get("sulphur_dioxide", [None])[ai],
                    "co_mg_m3": round(co_ug / 1000.0, 3) if co_ug is not None else None,
                    "aod_550": aq_h.get("aerosol_optical_depth", [None])[ai],
                    "source": "open_meteo_archive_cams",
                }
            )
        return rows
