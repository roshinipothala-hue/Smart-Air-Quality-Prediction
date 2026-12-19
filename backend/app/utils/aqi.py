"""Official Indian CPCB National Air Quality Index (NAQI) calculation.

Reference: CPCB National Air Quality Index Technical Report (2014).
Units expected:
  PM2.5, PM10, NO2/NOx, O3, SO2: µg/m³
  CO: mg/m³
"""
from __future__ import annotations

from typing import Optional

# (conc_low, conc_high, aqi_low, aqi_high)
BREAKPOINTS: dict[str, list[tuple[float, float, float, float]]] = {
    "pm25": [
        (0, 30, 0, 50),
        (30, 60, 51, 100),
        (60, 90, 101, 200),
        (90, 120, 201, 300),
        (120, 250, 301, 400),
        (250, 380, 401, 500),
    ],
    "pm10": [
        (0, 50, 0, 50),
        (50, 100, 51, 100),
        (100, 250, 101, 200),
        (250, 350, 201, 300),
        (350, 430, 301, 400),
        (430, 510, 401, 500),
    ],
    "no2": [
        (0, 40, 0, 50),
        (40, 80, 51, 100),
        (80, 180, 101, 200),
        (180, 280, 201, 300),
        (280, 400, 301, 400),
        (400, 520, 401, 500),
    ],
    "o3": [
        (0, 50, 0, 50),
        (50, 100, 51, 100),
        (100, 168, 101, 200),
        (168, 208, 201, 300),
        (208, 748, 301, 400),
        (748, 1000, 401, 500),
    ],
    "so2": [
        (0, 40, 0, 50),
        (40, 80, 51, 100),
        (80, 380, 101, 200),
        (380, 800, 201, 300),
        (800, 1600, 301, 400),
        (1600, 2100, 401, 500),
    ],
    "co": [
        (0.0, 1.0, 0, 50),
        (1.0, 2.0, 51, 100),
        (2.0, 10.0, 101, 200),
        (10.0, 17.0, 201, 300),
        (17.0, 34.0, 301, 400),
        (34.0, 50.0, 401, 500),
    ],
}


def compute_sub_index(pollutant: str, concentration: Optional[float]) -> Optional[float]:
    if concentration is None or concentration < 0:
        return None
    key = pollutant.lower()
    if key == "nox":
        key = "no2"
    table = BREAKPOINTS.get(key)
    if not table:
        return None
    for c_lo, c_hi, i_lo, i_hi in table:
        if concentration <= c_hi:
            span = c_hi - c_lo
            if span <= 0:
                return float(i_lo)
            return round(i_lo + ((concentration - c_lo) / span) * (i_hi - i_lo), 1)
    # Above highest breakpoint: cap at 500 (CPCB NAQI standard ceiling)
    return 500.0


def aqi_category(aqi: Optional[float]) -> str:
    if aqi is None:
        return "Unavailable"
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Satisfactory"
    if aqi <= 200:
        return "Moderate"
    if aqi <= 300:
        return "Poor"
    if aqi <= 400:
        return "Very Poor"
    return "Severe"


def compute_cpcb_aqi(
    pm25: Optional[float] = None,
    pm10: Optional[float] = None,
    no2: Optional[float] = None,
    o3: Optional[float] = None,
    so2: Optional[float] = None,
    co_mg_m3: Optional[float] = None,
) -> tuple[Optional[float], str, Optional[str]]:
    """Return (aqi_value, category, dominant_pollutant)."""
    sub_indices: dict[str, float] = {}
    for key, val in [
        ("pm25", pm25),
        ("pm10", pm10),
        ("no2", no2),
        ("o3", o3),
        ("so2", so2),
        ("co", co_mg_m3),
    ]:
        si = compute_sub_index(key, val)
        if si is not None:
            sub_indices[key] = si

    if not sub_indices:
        return None, "Unavailable", None

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    aqi_val = round(sub_indices[dominant], 1)
    return aqi_val, aqi_category(aqi_val), dominant.upper()
