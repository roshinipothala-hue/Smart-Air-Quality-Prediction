from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api import get_job, list_jobs
from app.config import get_settings
from app.database import get_db, get_db_backend_info
from app.models import ModelVersion

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    latest = db.scalars(
        select(ModelVersion)
        .where(ModelVersion.status == "trained")
        .order_by(desc(ModelVersion.trained_at))
        .limit(1)
    ).first()
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": get_db_backend_info(),
        "live_fetch_enabled": settings.enable_live_fetch,
        "active_model": latest.model_name if latest else "CAMS_NWP_Uncalibrated",
        "active_model_version": latest.version if latest else "nwp-live",
        "coupling_mode": "wrf_chem" if settings.wrf_chem_enabled else "physics_guided_ml_approximation",
    }


@router.get("/jobs/{job_id}")
def job_status(job_id: str):
    job = get_job(job_id)
    if job is None:
        return {"job_id": job_id, "status": "not_found"}
    return job


@router.get("/jobs")
def recent_jobs():
    return {"jobs": list_jobs(15)}
