"""WRF-Chem NetCDF integration adapter.

When WRF_CHEM_ENABLED=true and a valid wrfout_d01_* NetCDF file is mounted,
reads coupled meteorological and chemical output arrays using xarray.
When unavailable, clearly reports status='unavailable' so the platform explicitly
distinguishes physics-guided ML approximation from actual WRF-Chem output.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import get_settings


class WRFChemService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def status(self) -> dict[str, Any]:
        path_str = self.settings.wrf_chem_output_path.strip()
        if not self.settings.wrf_chem_enabled or not path_str:
            return {
                "available": False,
                "status": "not_configured",
                "reason": (
                    "WRF-Chem output file not configured. Running modular physics-guided ML "
                    "coupled approximation instead (clearly labeled as non-WRF-Chem)."
                ),
            }
        path = Path(path_str)
        if not path.exists():
            return {
                "available": False,
                "status": "missing_file",
                "reason": f"Configured WRF_CHEM_OUTPUT_PATH does not exist: {path_str}",
            }
        try:
            import xarray as xr  # type: ignore

            with xr.open_dataset(path) as ds:
                vars_present = [v for v in ("T2", "U10", "V10", "PBLH", "PM2_5_DRY", "PM10", "o3", "no2") if v in ds.data_vars]
                return {
                    "available": len(vars_present) > 0,
                    "status": "connected" if vars_present else "incomplete_dataset",
                    "variables": vars_present,
                    "path": path_str,
                }
        except ImportError:
            return {
                "available": False,
                "status": "missing_dependency",
                "reason": "xarray/netCDF4 packages are not installed in this runtime.",
            }
        except Exception as exc:
            return {
                "available": False,
                "status": "error",
                "reason": str(exc),
            }
