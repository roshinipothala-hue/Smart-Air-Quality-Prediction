"""Validation metrics service reading actual chronological evaluation results."""
from __future__ import annotations

from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import ModelValidationMetric, ModelVersion


def get_validation_summary(db: Session) -> dict[str, Any]:
    metrics = db.scalars(
        select(ModelValidationMetric).order_by(
            ModelValidationMetric.target,
            ModelValidationMetric.horizon_hours,
            ModelValidationMetric.regime,
        )
    ).all()

    latest_trained = db.scalars(
        select(ModelVersion)
        .where(ModelVersion.status == "trained")
        .order_by(desc(ModelVersion.trained_at))
        .limit(1)
    ).first()

    all_versions = db.scalars(select(ModelVersion).order_by(desc(ModelVersion.trained_at))).all()

    return {
        "has_evaluated_model": latest_trained is not None and len(metrics) > 0,
        "active_model": {
            "model_name": latest_trained.model_name,
            "version": latest_trained.version,
            "architecture": latest_trained.architecture,
            "trained_at": latest_trained.trained_at.isoformat() if latest_trained.trained_at else None,
            "train_samples": latest_trained.train_samples,
            "val_samples": latest_trained.val_samples,
            "test_samples": latest_trained.test_samples,
            "train_period_start": latest_trained.train_period_start.isoformat() if latest_trained.train_period_start else None,
            "train_period_end": latest_trained.train_period_end.isoformat() if latest_trained.train_period_end else None,
            "notes": latest_trained.notes,
        }
        if latest_trained
        else None,
        "scatter_samples": (latest_trained.metrics_json or {}).get("scatter_samples", {}) if latest_trained else {},
        "metrics": [
            {
                "model_name": m.model_name,
                "model_version": m.model_version,
                "target": m.target,
                "horizon_hours": m.horizon_hours,
                "regime": m.regime,
                "mae": m.mae,
                "rmse": m.rmse,
                "mbe": m.mbe,
                "r2": m.r2,
                "skill_vs_persistence": m.skill_vs_persistence,
                "skill_vs_baseline": m.skill_vs_baseline,
                "sample_count": m.sample_count,
                "evaluated_at": m.evaluated_at.isoformat() if m.evaluated_at else None,
            }
            for m in metrics
        ],
        "model_registry": [
            {
                "model_name": v.model_name,
                "version": v.version,
                "architecture": v.architecture,
                "status": v.status,
                "trained_at": v.trained_at.isoformat() if v.trained_at else None,
                "notes": v.notes,
            }
            for v in all_versions
        ],
        "split_methodology": "Strict chronological 70% Train / 15% Validation / 15% Test split with causal lag features (no future leakage).",
        "disclaimer": (
            "Metrics reflect real hold-out evaluation against historical Open-Meteo Archive + CAMS hourly data. "
            "No metrics are fabricated. Click 'Train / Re-evaluate Model' on System Status or Validation to run training."
            if not metrics
            else "All metrics computed on strict chronological hold-out test data; skill_vs_persistence = 1 - (RMSE_model / RMSE_persistence)."
        ),
    }
