"""Satellite data adapters: NASA FIRMS VIIRS active fires & AOD/Sentinel-5P metadata."""
from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import get_settings
from app.utils.meteorology import haversine_km, initial_bearing_deg
from app.utils.stations_catalog import DELHI_CENTER

logger = logging.getLogger(__name__)

# Bounding box covering Punjab, Haryana, western UP, Rajasthan border & Delhi NCR
NORTH_INDIA_BBOX = "73.5,27.0,79.5,32.5"


def _region_for_coord(lat: float, lon: float) -> str:
    if lat >= 29.8 and lon <= 76.9:
        return "Punjab"
    if 27.6 <= lat < 30.8 and 74.4 <= lon <= 77.6:
        if 28.4 <= lat <= 28.9 and 76.8 <= lon <= 77.4:
            return "Delhi NCR"
        return "Haryana"
    if lon > 77.4:
        return "Western Uttar Pradesh"
    return "Rajasthan / Border"


class SatelliteService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def firms_configured(self) -> bool:
        return bool(self.settings.nasa_firms_map_key.strip())

    def fetch_active_fires(self, day_range: int = 2) -> dict[str, Any]:
        """Fetch real active fire detections from NASA FIRMS VIIRS API.

        When NASA_FIRMS_MAP_KEY is not configured, returns an empty list with
        an explicit 'not_configured' status. Never fabricates fire detections.
        """
        if not self.firms_configured:
            return {
                "status": "not_configured",
                "source": self.settings.nasa_firms_source,
                "fires": [],
                "error": (
                    "NASA_FIRMS_MAP_KEY not set. Obtain a free MAP_KEY from "
                    "https://firms.modaps.eosdis.nasa.gov/api/area/ and configure it in .env."
                ),
            }

        key = self.settings.nasa_firms_map_key.strip()
        src = self.settings.nasa_firms_source
        url = f"{self.settings.nasa_firms_base_url}/{key}/{src}/{NORTH_INDIA_BBOX}/{day_range}"
        try:
            with httpx.Client(timeout=httpx.Timeout(25.0)) as client:
                resp = client.get(url)
                resp.raise_for_status()
                text = resp.text.strip()
            if not text or text.lower().startswith("invalid"):
                return {
                    "status": "error",
                    "source": src,
                    "fires": [],
                    "error": f"NASA FIRMS returned invalid response: {text[:200]}",
                }
            reader = csv.DictReader(io.StringIO(text))
            fires: list[dict[str, Any]] = []
            for row in reader:
                try:
                    lat = float(row["latitude"])
                    lon = float(row["longitude"])
                    frp = float(row.get("frp") or 0.0)
                    bright = float(row.get("bright_ti4") or row.get("brightness") or 0.0)
                    acq_date = row.get("acq_date", "")
                    acq_time = str(row.get("acq_time", "0000")).zfill(4)
                    dt_str = f"{acq_date}T{acq_time[:2]}:{acq_time[2:]}:00+00:00"
                    acq_dt = datetime.fromisoformat(dt_str)
                    dist = haversine_km(lat, lon, DELHI_CENTER[0], DELHI_CENTER[1])
                    brg = initial_bearing_deg(lat, lon, DELHI_CENTER[0], DELHI_CENTER[1])
                    fires.append(
                        {
                            "source": src,
                            "latitude": round(lat, 5),
                            "longitude": round(lon, 5),
                            "brightness": round(bright, 2),
                            "frp_mw": round(frp, 2),
                            "confidence": str(row.get("confidence", "nominal")),
                            "acq_datetime": acq_dt.isoformat(),
                            "satellite": str(row.get("satellite", "SNPP")),
                            "daynight": str(row.get("daynight", "D")),
                            "distance_to_delhi_km": round(dist, 1),
                            "bearing_to_delhi_deg": round(brg, 1),
                            "state_region": _region_for_coord(lat, lon),
                        }
                    )
                except Exception:
                    continue
            return {
                "status": "connected",
                "source": src,
                "fires": fires,
                "error": None,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            logger.warning("NASA FIRMS fetch failed: %s", exc)
            return {
                "status": "error",
                "source": src,
                "fires": [],
                "error": str(exc),
            }
