"""Inference helper for loading the latest trained ML artifact."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

from app.config import get_settings
from app.ml.features import FEATURE_COLUMNS, POLLUTANT_TARGETS
from app.ml.preprocessing import apply_median_imputer


def load_latest_artifact() -> Optional[dict[str, Any]]:
    path = Path(get_settings().model_artifacts_dir) / "latest_baseline.joblib"
    if not path.exists():
        return None
    try:
        return joblib.load(path)
    except Exception:
        return None


def predict_horizon_blend(
    artifact: Optional[dict[str, Any]],
    latest_feature_row: pd.DataFrame,
    cams_base: dict[str, float],
    horizon_hour: int,
) -> tuple[dict[str, float], dict[str, float], str, str]:
    """Blend trained ML horizon model predictions with live CAMS NWP forecast.

    Returns (predictions, half_widths_80pct, model_name, model_version).
    When no trained artifact exists, returns live CAMS forecast with growing
    uncertainty bounds and honestly names the source 'CAMS_NWP_Uncalibrated'.
    """
    if artifact is None or latest_feature_row.empty:
        hw = {
            "pm25": round(max(8.0, cams_base["pm25"] * (0.14 + 0.004 * horizon_hour)), 2),
            "pm10": round(max(12.0, cams_base["pm10"] * (0.14 + 0.004 * horizon_hour)), 2),
            "nox": round(max(6.0, cams_base["nox"] * (0.16 + 0.004 * horizon_hour)), 2),
            "o3": round(max(6.0, cams_base["o3"] * (0.14 + 0.003 * horizon_hour)), 2),
        }
        return cams_base, hw, "CAMS_NWP_Uncalibrated", "nwp-live"

    # Select nearest horizon key (24 / 48 / 72)
    available_h = sorted(int(k) for k in artifact.get("models", {}).keys())
    if not available_h:
        return cams_base, {t: 15.0 for t in POLLUTANT_TARGETS}, "CAMS_NWP_Uncalibrated", "nwp-live"

    h_key = str(min(available_h, key=lambda x: abs(x - horizon_hour)))
    medians = artifact["medians"][h_key]
    models = artifact["models"][h_key]
    q90_map = artifact.get("residual_q90", {}).get(h_key, {})

    x = apply_median_imputer(latest_feature_row, FEATURE_COLUMNS, medians)
    preds: dict[str, float] = {}
    hw: dict[str, float] = {}

    # Weight ML model smoothly with CAMS diurnal timing (keeps realistic hourly phase)
    ml_weight = 0.45 if horizon_hour <= 24 else (0.55 if horizon_hour <= 48 else 0.50)

    for target in POLLUTANT_TARGETS:
        reg = models.get(target)
        base_val = float(cams_base.get(target, 30.0))
        if reg is not None:
            ml_val = float(np.clip(reg.predict(x)[0], 1.0, 1200.0))
            preds[target] = round((1.0 - ml_weight) * base_val + ml_weight * ml_val, 2)
        else:
            preds[target] = round(base_val, 2)
        base_hw = float(q90_map.get(target, base_val * 0.20))
        horizon_scale = 0.72 + 0.008 * horizon_hour
        hw[target] = round(max(3.0, base_hw * horizon_scale), 2)

    return preds, hw, f"{artifact.get('architecture', 'ML')}+Coupled", str(artifact.get("version", "v1"))
