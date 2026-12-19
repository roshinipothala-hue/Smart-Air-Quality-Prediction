"""Physical consistency constraints for predicted pollutant states."""
from __future__ import annotations


def enforce_pollutant_constraints(
    pm25: float,
    pm10: float,
    nox: float,
    o3: float,
) -> tuple[float, float, float, float]:
    """Guarantee nonnegative, physically bounded concentrations with PM10 >= PM2.5."""
    pm25_c = max(1.0, min(950.0, float(pm25)))
    pm10_c = max(pm25_c, min(1400.0, float(pm10)))
    nox_c = max(1.0, min(650.0, float(nox)))
    o3_c = max(1.0, min(420.0, float(o3)))
    return round(pm25_c, 2), round(pm10_c, 2), round(nox_c, 2), round(o3_c, 2)
