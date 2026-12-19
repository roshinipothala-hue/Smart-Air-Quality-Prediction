"""Simplified Gaussian-advection plume dispersion model for regional fire detections.

Computes downwind plume envelopes and relative Delhi NCR exposure index from
detected active fire hotspots (e.g. NASA FIRMS VIIRS) using wind speed, wind
direction, and PBL mixing depth.

Scientific caveat: Clearly distinguishes detected fire pixels, modeled plume
footprints, and observed Delhi NCR PM2.5 concentrations. Does NOT assert
deterministic causation without chemical-transport source apportionment.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Optional

from app.utils.meteorology import haversine_km, initial_bearing_deg
from app.utils.stations_catalog import DELHI_CENTER


def _destination_point(lat: float, lon: float, bearing_deg: float, distance_km: float) -> tuple[float, float]:
    r = 6371.0
    ang = distance_km / r
    brg = math.radians(bearing_deg)
    lat1 = math.radians(lat)
    lon1 = math.radians(lon)
    lat2 = math.asin(math.sin(lat1) * math.cos(ang) + math.cos(lat1) * math.sin(ang) * math.cos(brg))
    lon2 = lon1 + math.atan2(
        math.sin(brg) * math.sin(ang) * math.cos(lat1),
        math.cos(ang) - math.sin(lat1) * math.sin(lat2),
    )
    return round(math.degrees(lat2), 5), round(math.degrees(lon2), 5)


def _angular_diff_deg(a: float, b: float) -> float:
    return abs(((a - b + 180.0) % 360.0) - 180.0)


def compute_plume_dispersion(
    fires: list[dict[str, Any]],
    wind_speed_ms: float,
    wind_direction_from_deg: float,
    pbl_height_m: float,
    observed_pm25: Optional[float] = None,
    transport_hours: int = 24,
) -> dict[str, Any]:
    """Model downwind plume footprints and potential Delhi NCR exposure."""
    ws = max(0.5, float(wind_speed_ms))
    # Wind blows TO (direction_from + 180)
    transport_to_deg = (float(wind_direction_from_deg) + 180.0) % 360.0
    pbl = max(120.0, float(pbl_height_m))

    # Distance travelled in transport_hours (capped at 450 km for visual domain)
    travel_km_24h = min(450.0, max(35.0, ws * 3.6 * transport_hours))

    # Crosswind Gaussian spread parameter σ_y grows with distance & inverse stability
    spread_deg = max(10.0, min(28.0, 22.0 - 0.01 * min(1000.0, pbl) + 8.0 / (ws + 1.0)))

    plumes: list[dict[str, Any]] = []
    aligned_fire_count = 0
    exposure_sum = 0.0

    # Group/select top-FRP fires so map polygons remain responsive
    sorted_fires = sorted(fires, key=lambda f: float(f.get("frp_mw") or 0.0), reverse=True)
    for idx, fire in enumerate(sorted_fires[:40]):
        flat = float(fire["latitude"])
        flon = float(fire["longitude"])
        frp = max(1.0, float(fire.get("frp_mw") or 10.0))
        dist_delhi = haversine_km(flat, flon, DELHI_CENTER[0], DELHI_CENTER[1])
        brg_to_delhi = initial_bearing_deg(flat, flon, DELHI_CENTER[0], DELHI_CENTER[1])
        angle_err = _angular_diff_deg(transport_to_deg, brg_to_delhi)

        # Gaussian crosswind weighting for Delhi exposure
        crosswind_weight = math.exp(-0.5 * (angle_err / spread_deg) ** 2)
        # Longitudinal decay + PBL trapping
        dist_decay = math.exp(-dist_delhi / max(120.0, travel_km_24h * 1.15))
        pbl_trap = max(0.4, min(2.0, 600.0 / pbl))
        contribution_index = round((frp / 50.0) * crosswind_weight * dist_decay * pbl_trap * 25.0, 2)
        exposure_sum += contribution_index

        is_aligned = angle_err <= 35.0
        if is_aligned:
            aligned_fire_count += 1

        # Build tapered plume cone polygon (origin -> left/right flanks at 6h, 12h, 24h)
        plume_len = min(travel_km_24h, max(60.0, 80.0 + frp * 1.4))
        steps = [0.3, 0.65, 1.0]
        left_pts = []
        right_pts = []
        for s in steps:
            d = plume_len * s
            half_width_km = d * math.tan(math.radians(min(22.0, spread_deg * 0.68)))
            center_lat, center_lon = _destination_point(flat, flon, transport_to_deg, d)
            left_pts.append(_destination_point(center_lat, center_lon, (transport_to_deg - 90) % 360, half_width_km))
            right_pts.append(_destination_point(center_lat, center_lon, (transport_to_deg + 90) % 360, half_width_km))

        polygon = [[flat, flon]] + [[p[0], p[1]] for p in left_pts] + [[p[0], p[1]] for p in reversed(right_pts)] + [[flat, flon]]
        eta_hours = round(dist_delhi / max(1.8, ws * 3.6), 1) if is_aligned else None

        plumes.append(
            {
                "id": f"plume_{idx + 1}",
                "origin": {"latitude": flat, "longitude": flon},
                "region": fire.get("state_region", "Regional"),
                "frp_mw": frp,
                "acq_datetime": fire.get("acq_datetime"),
                "distance_to_delhi_km": round(dist_delhi, 1),
                "bearing_to_delhi_deg": round(brg_to_delhi, 1),
                "alignment_error_deg": round(angle_err, 1),
                "aligned_toward_delhi": is_aligned,
                "estimated_arrival_hours": eta_hours,
                "exposure_contribution_index": contribution_index,
                "polygon": polygon,
            }
        )

    exposure_score = round(min(100.0, exposure_sum), 1)
    if not fires:
        exposure_band = "No active fire detections loaded"
    elif exposure_score >= 60:
        exposure_band = "High potential transport exposure"
    elif exposure_score >= 25:
        exposure_band = "Moderate potential transport exposure"
    else:
        exposure_band = "Low potential transport exposure"

    # Trajectory corridor arrow from NW upwind sector (for visualization even when FIRMS key unset)
    upwind_start = _destination_point(DELHI_CENTER[0], DELHI_CENTER[1], float(wind_direction_from_deg), min(280.0, travel_km_24h))
    trajectory_points = []
    for h in (0, 6, 12, 18, 24):
        d = min(300.0, ws * 3.6 * h)
        lat_p, lon_p = _destination_point(upwind_start[0], upwind_start[1], transport_to_deg, d)
        trajectory_points.append({"hour": h, "latitude": lat_p, "longitude": lon_p})

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_type": "simplified_gaussian_advection_dispersion",
        "disclaimer": (
            "Plumes are simplified Gaussian-advection dispersion estimates based on current wind vector "
            "and PBL depth. Satellite fire detections indicate thermal anomalies and do NOT by themselves "
            "prove causation of observed Delhi NCR PM2.5."
        ),
        "meteorology": {
            "wind_speed_ms": round(ws, 2),
            "wind_direction_from_deg": round(float(wind_direction_from_deg), 1),
            "transport_to_deg": round(transport_to_deg, 1),
            "pbl_height_m": round(pbl, 1),
            "travel_distance_24h_km": round(travel_km_24h, 1),
        },
        "fire_count_total": len(fires),
        "fire_count_aligned_delhi": aligned_fire_count,
        "exposure_score": exposure_score,
        "exposure_band": exposure_band,
        "observed_delhi_pm25_ugm3": observed_pm25,
        "transport_corridor": trajectory_points,
        "plumes": plumes,
    }
