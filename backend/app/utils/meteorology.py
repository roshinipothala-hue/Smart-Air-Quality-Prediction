"""Meteorological diagnostics for boundary layer stability, inversions, and transport."""
from __future__ import annotations

import math
from typing import Optional

from app.config import get_settings


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def initial_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def wind_to_uv(speed_ms: float, direction_from_deg: float) -> tuple[float, float]:
    """Convert meteorological wind (direction wind comes FROM) to u (east), v (north) m/s."""
    rad = math.radians(direction_from_deg)
    u = -speed_ms * math.sin(rad)
    v = -speed_ms * math.cos(rad)
    return round(u, 3), round(v, 3)


def cardinal_direction(deg: Optional[float]) -> str:
    if deg is None:
        return "N/A"
    dirs = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    idx = int(((deg % 360.0) + 11.25) / 22.5) % 16
    return dirs[idx]


def classify_inversion(
    strength_c_per_100m: float,
    weak_thresh: Optional[float] = None,
    mod_thresh: Optional[float] = None,
    strong_thresh: Optional[float] = None,
) -> str:
    settings = get_settings()
    wt = settings.inversion_weak_threshold_c_per_100m if weak_thresh is None else weak_thresh
    mt = settings.inversion_moderate_threshold_c_per_100m if mod_thresh is None else mod_thresh
    st = settings.inversion_strong_threshold_c_per_100m if strong_thresh is None else strong_thresh
    if strength_c_per_100m >= st:
        return "Strong inversion"
    if strength_c_per_100m >= mt:
        return "Moderate inversion"
    if strength_c_per_100m > wt:
        return "Weak inversion"
    return "No significant inversion"


def pasquill_stability_class(
    solar_wm2: Optional[float],
    wind_speed_ms: Optional[float],
    cloud_cover_pct: Optional[float] = None,
    is_day: Optional[bool] = None,
) -> str:
    ws = max(0.2, wind_speed_ms if wind_speed_ms is not None else 2.0)
    sol = max(0.0, solar_wm2 if solar_wm2 is not None else 0.0)
    cc = cloud_cover_pct if cloud_cover_pct is not None else 25.0
    day = (sol > 15.0) if is_day is None else is_day

    if day:
        if sol >= 600:
            if ws < 2:
                return "A (Very Unstable)"
            if ws < 5:
                return "B (Moderately Unstable)"
            return "C (Slightly Unstable)"
        if sol >= 300:
            if ws < 2:
                return "B (Moderately Unstable)"
            if ws < 5:
                return "C (Slightly Unstable)"
            return "D (Neutral)"
        if ws < 3:
            return "C (Slightly Unstable)"
        return "D (Neutral)"
    # Nighttime
    if cc >= 50:
        return "D (Neutral)" if ws >= 3 else "E (Slightly Stable)"
    if ws < 2.5:
        return "F (Moderately Stable)"
    if ws < 4.0:
        return "E (Slightly Stable)"
    return "D (Neutral)"


def estimate_vertical_profile_and_inversion(
    surface_temp_c: float,
    temp_1000hpa_c: Optional[float] = None,
    temp_950hpa_c: Optional[float] = None,
    temp_925hpa_c: Optional[float] = None,
    temp_850hpa_c: Optional[float] = None,
    solar_wm2: Optional[float] = None,
    wind_speed_ms: Optional[float] = None,
    humidity_pct: Optional[float] = None,
    cloud_cover_pct: Optional[float] = None,
    observed_pbl_m: Optional[float] = None,
    hour_ist: int = 12,
    surface_pressure_hpa: Optional[float] = None,
) -> dict:
    """Build vertical temperature profile (m AGL) and compute inversion diagnostics.

    Uses model pressure-level temperatures when available (e.g. Open-Meteo 1000/950/925/850 hPa).
    Where upper-air observations are unavailable, clearly marks profile points as
    'modeled_estimate' rather than direct radiosonde measurements.
    """
    ws = max(0.3, wind_speed_ms if wind_speed_ms is not None else 2.0)
    sol = max(0.0, solar_wm2 if solar_wm2 is not None else 0.0)
    rh = humidity_pct if humidity_pct is not None else 60.0
    cc = cloud_cover_pct if cloud_cover_pct is not None else 20.0

    # Standard geopotential heights above Delhi (~216m MSL) for pressure levels
    psfc = surface_pressure_hpa if surface_pressure_hpa is not None else 988.0

    has_pressure_levels = any(v is not None for v in (temp_950hpa_c, temp_925hpa_c, temp_850hpa_c))

    # Diurnal boundary-layer cooling/heating curve when pressure-level data is absent
    is_night_or_early = hour_ist < 8 or hour_ist >= 18
    radiative_cooling_factor = 1.0 if is_night_or_early else max(0.0, 1.0 - sol / 550.0)
    clear_sky_factor = max(0.25, 1.0 - cc / 110.0)
    calm_wind_factor = max(0.2, min(1.3, 2.8 / (ws + 0.8)))

    if has_pressure_levels:
        # Derive approximate AGL height from hypsometric approximation
        t_k = surface_temp_c + 273.15
        scale_h = 29.27 * t_k

        def agl_for(p_hpa: float) -> float:
            if p_hpa >= psfc:
                return 10.0
            return max(25.0, round(scale_h * math.log(psfc / p_hpa), 0))

        t950 = temp_950hpa_c if temp_950hpa_c is not None else (surface_temp_c - 1.5)
        t925 = temp_925hpa_c if temp_925hpa_c is not None else (t950 - 1.2)
        t850 = temp_850hpa_c if temp_850hpa_c is not None else (t925 - 4.5)

        h950 = max(180.0, agl_for(950.0))
        h925 = max(h950 + 180.0, agl_for(925.0))
        h850 = max(h925 + 450.0, agl_for(850.0))

        # Near-surface layer interpolation including shallow nocturnal inversion estimate
        shallow_delta = (
            1.6 * radiative_cooling_factor * clear_sky_factor * calm_wind_factor
            if is_night_or_early
            else -0.8 * min(1.0, sol / 450.0)
        )
        t100 = round(surface_temp_c + shallow_delta * 0.65, 2)
        t200 = round(surface_temp_c + shallow_delta * 0.85, 2)

        profile = [
            {"height_m": 2, "pressure_hpa": round(psfc, 1), "temp_c": round(surface_temp_c, 2), "data_type": "surface_model"},
            {"height_m": 100, "pressure_hpa": round(psfc - 11.5, 1), "temp_c": t100, "data_type": "estimated_interpolation"},
            {"height_m": 200, "pressure_hpa": round(psfc - 23.0, 1), "temp_c": t200, "data_type": "estimated_interpolation"},
            {"height_m": int(h950), "pressure_hpa": 950.0, "temp_c": round(t950, 2), "data_type": "nwp_pressure_level"},
            {"height_m": int(h925), "pressure_hpa": 925.0, "temp_c": round(t925, 2), "data_type": "nwp_pressure_level"},
            {"height_m": int(h850), "pressure_hpa": 850.0, "temp_c": round(t850, 2), "data_type": "nwp_pressure_level"},
        ]
        source_note = "nwp_pressure_levels_with_near_surface_estimate"
    else:
        # Physically parameterized lapse profile when only surface meteorology is present
        env_lapse = -0.65  # °C per 100 m standard troposphere
        inv_bonus = 1.9 * radiative_cooling_factor * clear_sky_factor * calm_wind_factor
        inv_depth_m = 260.0 if is_night_or_early else 140.0
        heights = [2, 100, 200, 350, 600, 1000, 1500]
        profile = []
        for h in heights:
            if h == 2:
                t = surface_temp_c
            elif h <= inv_depth_m:
                t = surface_temp_c + (inv_bonus * (h / inv_depth_m)) + (env_lapse * (h / 100.0) * 0.2)
            else:
                t_top = surface_temp_c + inv_bonus + (env_lapse * (inv_depth_m / 100.0) * 0.2)
                t = t_top + env_lapse * ((h - inv_depth_m) / 100.0)
            p = psfc * math.exp(-h / (29.27 * (surface_temp_c + 273.15)))
            profile.append(
                {
                    "height_m": h,
                    "pressure_hpa": round(p, 1),
                    "temp_c": round(t, 2),
                    "data_type": "estimated_parameterized",
                }
            )
        source_note = "parameterized_estimate_no_radiosonde"

    # Compute maximum positive lapse rate (inversion strength in °C / 100 m) in lowest 1000 m
    max_strength = -0.65
    inv_base_m = 0.0
    inv_top_m = 0.0
    inv_top_temp = surface_temp_c
    for i in range(len(profile) - 1):
        p0, p1 = profile[i], profile[i + 1]
        if p0["height_m"] > 900:
            break
        dz = p1["height_m"] - p0["height_m"]
        if dz <= 0:
            continue
        lapse = ((p1["temp_c"] - p0["temp_c"]) / dz) * 100.0
        if lapse > max_strength:
            max_strength = lapse
            inv_base_m = float(p0["height_m"])
            inv_top_m = float(p1["height_m"])
            inv_top_temp = float(p1["temp_c"])

    strength = round(max(max_strength, -1.2), 3)
    classification = classify_inversion(strength)

    # Estimate PBL height if not provided by NWP model
    if observed_pbl_m is not None and observed_pbl_m > 0:
        pbl_m = float(observed_pbl_m)
        pbl_is_estimated = False
    else:
        convective_h = 180.0 + 1.55 * sol
        mechanical_h = 85.0 * ws
        suppression = 1.0 / (1.0 + max(0.0, strength) * 1.45)
        humidity_damping = 1.0 - max(0.0, (rh - 70.0) / 140.0)
        pbl_m = max(85.0, min(2600.0, (convective_h + mechanical_h) * suppression * humidity_damping))
        pbl_is_estimated = True

    # Bulk Richardson number approximation across lowest layer (0 -> 200 m)
    g = 9.81
    dz_ri = 200.0
    theta_sfc = surface_temp_c + 273.15
    theta_200 = profile[2]["temp_c"] + 273.15 + 0.0098 * dz_ri
    du_sq = max(0.5, (ws * 1.25) ** 2)
    ri_b = round((g / theta_sfc) * (theta_200 - theta_sfc) * dz_ri / du_sq, 3)

    stability = pasquill_stability_class(sol, ws, cc, is_day=(sol > 20.0))

    # Ventilation coefficient (m²/s) and normalized accumulation indicator (0-100)
    ventilation = pbl_m * ws
    accumulation_index = round(max(0.0, min(100.0, 100.0 * math.exp(-ventilation / 2600.0))), 1)

    return {
        "surface_temp_c": round(surface_temp_c, 2),
        "inversion_top_temp_c": round(inv_top_temp, 2),
        "inversion_base_m": inv_base_m if strength > 0 else 0.0,
        "inversion_top_m": inv_top_m if strength > 0 else 0.0,
        "inversion_strength_c_per_100m": strength,
        "pbl_height_m": round(pbl_m, 1),
        "pbl_is_estimated": pbl_is_estimated,
        "classification": classification,
        "stability_class": stability,
        "richardson_bulk": ri_b,
        "wind_speed_ms": round(ws, 2),
        "ventilation_coefficient_m2s": round(ventilation, 1),
        "accumulation_index": accumulation_index,
        "profile": profile,
        "profile_source": source_note,
        "is_estimated": True,
    }
