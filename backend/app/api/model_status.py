from __future__ import annotations

import threading

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api import complete_job, create_job, list_jobs
from app.database import SessionLocal, get_db, get_db_backend_info
from app.ml.convlstm_model import get_convlstm_status
from app.ml.gnn_model import get_gnn_status
from app.ml.train import train_and_evaluate
from app.models import (
    AirQualityObservation,
    DataSourceStatus,
    ModelVersion,
    MonitoringStation,
    PollutantForecast,
)
from app.schemas.api import TrainModelRequest
from app.services.forecasting_service import generate_72h_forecast
from app.services.preprocessing_service import ingest_live_data
from app.services.validation_service import get_validation_summary
from app.services.wrf_chem_service import WRFChemService

router = APIRouter(prefix="/api", tags=["validation_model"])


def _run_train_job(job_id: str, req: TrainModelRequest) -> None:
    db = SessionLocal()
    try:
        res = train_and_evaluate(db=db, history_days=req.history_days)
        # Refresh 72h forecast automatically with newly trained model
        fcst_res = generate_72h_forecast(db=db, enable_coupling=True)
        complete_job(job_id, result={"training": res, "forecast_refresh": fcst_res})
    except Exception as exc:
        complete_job(job_id, error=str(exc))
    finally:
        db.close()


def _run_refresh_job(job_id: str) -> None:
    db = SessionLocal()
    try:
        ingest_res = ingest_live_data(db)
        fcst_res = generate_72h_forecast(db=db, enable_coupling=True)
        complete_job(job_id, result={"ingestion": ingest_res, "forecast": fcst_res})
    except Exception as exc:
        complete_job(job_id, error=str(exc))
    finally:
        db.close()


@router.get("/validation/metrics")
def validation_metrics(db: Session = Depends(get_db)):
    return get_validation_summary(db)


@router.get("/model/status")
def model_status(db: Session = Depends(get_db)):
    sources = db.scalars(select(DataSourceStatus)).all()
    versions = db.scalars(select(ModelVersion).order_by(desc(ModelVersion.trained_at))).all()
    station_count = db.query(MonitoringStation).count()
    obs_count = db.query(AirQualityObservation).count()
    fcst_count = db.query(PollutantForecast).count()

    latest_trained = next((v for v in versions if v.status == "trained"), None)

    return {
        "database": get_db_backend_info(),
        "counts": {
            "stations": station_count,
            "air_quality_observations": obs_count,
            "pollutant_forecasts": fcst_count,
        },
        "active_model": {
            "name": latest_trained.model_name if latest_trained else "CAMS_NWP_Uncalibrated",
            "version": latest_trained.version if latest_trained else "nwp-live",
            "status": latest_trained.status if latest_trained else "baseline_untrained",
            "trained_at": latest_trained.trained_at.isoformat() if (latest_trained and latest_trained.trained_at) else None,
            "train_samples": latest_trained.train_samples if latest_trained else 0,
            "test_samples": latest_trained.test_samples if latest_trained else 0,
        },
        "deep_learning_runtime": {
            "convlstm": get_convlstm_status(),
            "gnn": get_gnn_status(),
        },
        "wrf_chem": WRFChemService().status(),
        "data_sources": [
            {
                "source_key": s.source_key,
                "display_name": s.display_name,
                "category": s.category,
                "status": s.status,
                "is_configured": s.is_configured,
                "last_success_at": s.last_success_at.isoformat() if s.last_success_at else None,
                "last_attempt_at": s.last_attempt_at.isoformat() if s.last_attempt_at else None,
                "records_fetched": s.records_fetched,
                "error_message": s.error_message,
                "config_hint": s.config_hint,
                "attribution": s.attribution,
            }
            for s in sources
        ],
        "model_registry": [
            {
                "model_name": v.model_name,
                "version": v.version,
                "architecture": v.architecture,
                "status": v.status,
                "trained_at": v.trained_at.isoformat() if v.trained_at else None,
                "train_samples": v.train_samples,
                "val_samples": v.val_samples,
                "test_samples": v.test_samples,
                "notes": v.notes,
            }
            for v in versions
        ],
        "recent_jobs": list_jobs(10),
    }


@router.post("/model/train")
def trigger_model_train(req: TrainModelRequest = TrainModelRequest()):
    job_id = create_job("train")
    t = threading.Thread(target=_run_train_job, args=(job_id, req), daemon=True)
    t.start()
    return {
        "job_id": job_id,
        "status": "accepted",
        "message": "Chronological ML training & evaluation started in background.",
    }


@router.post("/data/refresh")
def trigger_data_refresh():
    job_id = create_job("refresh")
    t = threading.Thread(target=_run_refresh_job, args=(job_id,), daemon=True)
    t.start()
    return {
        "job_id": job_id,
        "status": "accepted",
        "message": "Live environmental data ingestion & 72h forecast refresh started.",
    }
