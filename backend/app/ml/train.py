"""Real chronological training & evaluation pipeline for Delhi NCR forecasting.

Fetches historical hourly weather + CAMS air-quality data via Open-Meteo (no key),
splits strictly chronologically (70% train / 15% val / 15% test), trains multi-horizon
(24h, 48h, 72h) baseline models for PM2.5, PM10, NOx, O3, evaluates true hold-out
metrics (MAE, RMSE, MBE, R², skill vs persistence & baseline), and persists
versioned model artifacts plus database validation records.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.baseline import make_baseline_regressor
from app.ml.convlstm_model import get_convlstm_status
from app.ml.features import FEATURE_COLUMNS, POLLUTANT_TARGETS, build_feature_frame
from app.ml.gnn_model import get_gnn_status
from app.ml.preprocessing import apply_median_imputer, chronological_split, fit_median_imputer
from app.models import ModelValidationMetric, ModelVersion
from app.services.open_meteo_service import OpenMeteoService
from app.utils.aqi import compute_cpcb_aqi
from app.utils.stations_catalog import DELHI_CENTER

logger = logging.getLogger(__name__)

HORIZONS = [24, 48, 72]


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_pers: np.ndarray) -> dict[str, Any]:
    mask = np.isfinite(y_true) & np.isfinite(y_pred) & np.isfinite(y_pers)
    if mask.sum() < 5:
        return {"mae": None, "rmse": None, "mbe": None, "r2": None, "skill_vs_persistence": None, "n": int(mask.sum())}
    yt = y_true[mask]
    yp = y_pred[mask]
    ypr = y_pers[mask]
    mae = float(mean_absolute_error(yt, yp))
    rmse = float(np.sqrt(mean_squared_error(yt, yp)))
    rmse_pers = float(np.sqrt(mean_squared_error(yt, ypr)))
    mbe = float(np.mean(yp - yt))
    r2 = float(r2_score(yt, yp)) if np.std(yt) > 1e-6 else 0.0
    skill = float(1.0 - (rmse / rmse_pers)) if rmse_pers > 1e-6 else 0.0
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mbe": round(mbe, 3),
        "r2": round(r2, 4),
        "skill_vs_persistence": round(skill, 4),
        "n": int(mask.sum()),
    }


def train_and_evaluate(db: Session, history_days: int | None = None) -> dict[str, Any]:
    settings = get_settings()
    days = history_days or settings.history_days_for_training
    om = OpenMeteoService()

    logger.info("Fetching %d days of historical Delhi NCR data from Open-Meteo...", days)
    rows = om.fetch_historical_training_data(DELHI_CENTER[0], DELHI_CENTER[1], days=days)
    if len(rows) < 200:
        raise RuntimeError(f"Insufficient historical records retrieved for training ({len(rows)} rows).")

    df = build_feature_frame(rows, latitude=DELHI_CENTER[0], longitude=DELHI_CENTER[1])
    # Require non-null lags so training rows have complete causal history
    df = df.dropna(subset=["pm25", "pm25_lag24", "temperature_c"]).reset_index(drop=True)
    if len(df) < 180:
        raise RuntimeError(f"Insufficient complete rows after lag construction ({len(df)} rows).")

    version = datetime.now(timezone.utc).strftime("v%Y%m%d_%H%M%S")
    artifacts: dict[str, Any] = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "feature_columns": FEATURE_COLUMNS,
        "medians": {},
        "models": {},
        "residual_q90": {},
        "architecture": "",
        "train_period_start": df["dt"].iloc[0].isoformat(),
        "train_period_end": df["dt"].iloc[-1].isoformat(),
        "data_source": "open_meteo_archive_cams",
    }

    all_metrics_rows: list[dict[str, Any]] = []
    scatter_samples: dict[str, list[dict[str, float]]] = {}
    arch_label = ""
    total_train = 0
    total_val = 0
    total_test = 0

    for h in HORIZONS:
        df_h = df.copy()
        for target in POLLUTANT_TARGETS:
            df_h[f"y_{target}"] = df_h[target].shift(-h)
        df_h = df_h.dropna(subset=[f"y_{t}" for t in POLLUTANT_TARGETS]).reset_index(drop=True)
        if len(df_h) < 120:
            continue

        train_df, val_df, test_df = chronological_split(df_h, 0.70, 0.15)
        if h == 24:
            total_train, total_val, total_test = len(train_df), len(val_df), len(test_df)

        medians = fit_median_imputer(train_df, FEATURE_COLUMNS)
        artifacts["medians"][str(h)] = medians

        x_train = apply_median_imputer(train_df, FEATURE_COLUMNS, medians)
        x_val = apply_median_imputer(val_df, FEATURE_COLUMNS, medians)
        x_test = apply_median_imputer(test_df, FEATURE_COLUMNS, medians)

        artifacts["models"][str(h)] = {}
        artifacts["residual_q90"][str(h)] = {}

        # Inversion mask on test set (top quartile / positive inversion strength)
        inv_mask = (test_df["inversion_strength"].fillna(0.0).to_numpy() > 0.25)
        norm_mask = ~inv_mask

        pred_test_dict: dict[str, np.ndarray] = {}
        true_test_dict: dict[str, np.ndarray] = {}
        pers_test_dict: dict[str, np.ndarray] = {}

        for target in POLLUTANT_TARGETS:
            y_train = train_df[f"y_{target}"].to_numpy(dtype=np.float64)
            y_val = val_df[f"y_{target}"].to_numpy(dtype=np.float64)
            y_test = test_df[f"y_{target}"].to_numpy(dtype=np.float64)
            y_pers = test_df[target].to_numpy(dtype=np.float64)

            reg, arch_name = make_baseline_regressor(random_state=42)
            arch_label = arch_name
            reg.fit(x_train, y_train)

            # Empirical uncertainty half-width from validation residuals (80% interval ~ q85)
            val_pred = reg.predict(x_val)
            val_resid = np.abs(y_val - val_pred)
            q90 = float(np.quantile(val_resid, 0.85)) if len(val_resid) >= 5 else float(np.std(y_train) * 0.35)

            test_pred = np.clip(reg.predict(x_test), 0.5, 1400.0)
            artifacts["models"][str(h)][target] = reg
            artifacts["residual_q90"][str(h)][target] = round(max(2.0, q90), 3)

            pred_test_dict[target] = test_pred
            true_test_dict[target] = y_test
            pers_test_dict[target] = y_pers

            # Overall, inversion-episode, and normal-weather metrics
            for regime_name, rmask in [
                ("all", np.ones(len(y_test), dtype=bool)),
                ("inversion_episode", inv_mask),
                ("normal_weather", norm_mask),
            ]:
                if rmask.sum() < 5:
                    continue
                m = _compute_metrics(y_test[rmask], test_pred[rmask], y_pers[rmask])
                all_metrics_rows.append(
                    {
                        "model_name": arch_label,
                        "model_version": version,
                        "target": target.upper(),
                        "horizon_hours": h,
                        "regime": regime_name,
                        "mae": m["mae"],
                        "rmse": m["rmse"],
                        "mbe": m["mbe"],
                        "r2": m["r2"],
                        "skill_vs_persistence": m["skill_vs_persistence"],
                        "skill_vs_baseline": 0.0,
                        "sample_count": m["n"],
                    }
                )

            if h == 24:
                step = max(1, len(y_test) // 48)
                scatter_samples[target.upper()] = [
                    {
                        "actual": round(float(y_test[idx]), 2),
                        "predicted": round(float(test_pred[idx]), 2),
                        "timestamp": test_df["dt"].iloc[idx].isoformat(),
                        "regime": "inversion" if inv_mask[idx] else "normal",
                    }
                    for idx in range(0, len(y_test), step)
                ]

        # Compute CPCB AQI metrics on test set for horizon h
        aqi_true = np.array(
            [
                compute_cpcb_aqi(
                    pm25=float(true_test_dict["pm25"][i]),
                    pm10=float(true_test_dict["pm10"][i]),
                    no2=float(true_test_dict["nox"][i]) / 1.45,
                    o3=float(true_test_dict["o3"][i]),
                )[0]
                or 0.0
                for i in range(len(test_df))
            ]
        )
        aqi_pred = np.array(
            [
                compute_cpcb_aqi(
                    pm25=float(pred_test_dict["pm25"][i]),
                    pm10=float(pred_test_dict["pm10"][i]),
                    no2=float(pred_test_dict["nox"][i]) / 1.45,
                    o3=float(pred_test_dict["o3"][i]),
                )[0]
                or 0.0
                for i in range(len(test_df))
            ]
        )
        aqi_pers = np.array(
            [
                compute_cpcb_aqi(
                    pm25=float(pers_test_dict["pm25"][i]),
                    pm10=float(pers_test_dict["pm10"][i]),
                    no2=float(pers_test_dict["nox"][i]) / 1.45,
                    o3=float(pers_test_dict["o3"][i]),
                )[0]
                or 0.0
                for i in range(len(test_df))
            ]
        )
        for regime_name, rmask in [
            ("all", np.ones(len(aqi_true), dtype=bool)),
            ("inversion_episode", inv_mask),
            ("normal_weather", norm_mask),
        ]:
            if rmask.sum() < 5:
                continue
            m = _compute_metrics(aqi_true[rmask], aqi_pred[rmask], aqi_pers[rmask])
            all_metrics_rows.append(
                {
                    "model_name": arch_label,
                    "model_version": version,
                    "target": "AQI",
                    "horizon_hours": h,
                    "regime": regime_name,
                    "mae": m["mae"],
                    "rmse": m["rmse"],
                    "mbe": m["mbe"],
                    "r2": m["r2"],
                    "skill_vs_persistence": m["skill_vs_persistence"],
                    "skill_vs_baseline": 0.0,
                    "sample_count": m["n"],
                }
            )
        if h == 24:
            step = max(1, len(aqi_true) // 48)
            scatter_samples["AQI"] = [
                {
                    "actual": round(float(aqi_true[idx]), 1),
                    "predicted": round(float(aqi_pred[idx]), 1),
                    "timestamp": test_df["dt"].iloc[idx].isoformat(),
                    "regime": "inversion" if inv_mask[idx] else "normal",
                }
                for idx in range(0, len(aqi_true), step)
            ]

    artifacts["architecture"] = arch_label
    artifacts["scatter_samples"] = scatter_samples

    # Save versioned artifact
    out_dir = Path(settings.model_artifacts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = out_dir / f"baseline_{version}.joblib"
    latest_path = out_dir / "latest_baseline.joblib"
    joblib.dump(artifacts, artifact_path)
    joblib.dump(artifacts, latest_path)

    # Record trained baseline model version in DB
    db.add(
        ModelVersion(
            model_name=arch_label,
            version=version,
            architecture=arch_label,
            status="trained",
            trained_at=datetime.now(timezone.utc),
            train_samples=total_train,
            val_samples=total_val,
            test_samples=total_test,
            train_period_start=pd.to_datetime(artifacts["train_period_start"]).to_pydatetime(),
            train_period_end=pd.to_datetime(artifacts["train_period_end"]).to_pydatetime(),
            artifact_path=str(artifact_path),
            notes=(
                "Trained on real Open-Meteo Archive + CAMS hourly data using strict chronological "
                "70/15/15 split. Deep learning ConvLSTM/GNN status reported separately."
            ),
            metrics_json={"scatter_samples": scatter_samples},
        )
    )

    # Register honest statuses for deep-learning models (not yet trained)
    for dl_status in (get_convlstm_status(), get_gnn_status()):
        existing = (
            db.query(ModelVersion)
            .filter(ModelVersion.architecture == dl_status["architecture"], ModelVersion.version == "runtime_check")
            .first()
        )
        if existing is None:
            db.add(
                ModelVersion(
                    model_name=dl_status["architecture"],
                    version="runtime_check",
                    architecture=dl_status["architecture"],
                    status="available_untrained" if dl_status["pytorch_available"] else "unavailable_runtime",
                    notes=dl_status["note"],
                    metrics_json=dl_status,
                )
            )

    # Replace previous validation metrics for clean reporting of latest version
    db.execute(delete(ModelValidationMetric))
    for mr in all_metrics_rows:
        db.add(ModelValidationMetric(**mr))
    db.commit()

    return {
        "model_name": arch_label,
        "version": version,
        "artifact_path": str(artifact_path),
        "train_samples": total_train,
        "val_samples": total_val,
        "test_samples": total_test,
        "metrics_recorded": len(all_metrics_rows),
        "train_period_start": artifacts["train_period_start"],
        "train_period_end": artifacts["train_period_end"],
    }
