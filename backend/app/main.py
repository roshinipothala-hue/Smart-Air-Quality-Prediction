"""FastAPI entrypoint for Delhi NCR Coupled Weather–Chemistry Forecasting System."""
from __future__ import annotations

import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import desc, select

from app.api import dashboard, forecast, health, inversion, model_status, observations, satellite, weather
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.ml.convlstm_model import get_convlstm_status
from app.ml.gnn_model import get_gnn_status
from app.models import AirQualityObservation, ModelVersion, PollutantForecast
from app.services.forecasting_service import generate_72h_forecast
from app.services.preprocessing_service import (
    ingest_live_data,
    init_data_source_statuses,
    seed_stations,
)

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _bootstrap_background() -> None:
    """Populate initial live observations & 72h forecast without blocking startup."""
    db = SessionLocal()
    try:
        obs_count = db.query(AirQualityObservation).count()
        fcst_count = db.query(PollutantForecast).count()
        if obs_count == 0 and settings.enable_live_fetch:
            logger.info("Bootstrapping live Open-Meteo weather & air-quality data...")
            res = ingest_live_data(db)
            logger.info("Initial ingestion result: %s", res)
        if fcst_count == 0 and settings.enable_live_fetch:
            logger.info("Generating initial 72-hour coupled forecast...")
            fcst = generate_72h_forecast(db, enable_coupling=True)
            logger.info("Initial forecast result: %s", fcst)
    except Exception as exc:
        logger.warning("Background bootstrap skipped/failed: %s", exc)
    finally:
        db.close()


def _register_dl_runtime_statuses() -> None:
    db = SessionLocal()
    try:
        for dl in (get_convlstm_status(), get_gnn_status()):
            exists = (
                db.query(ModelVersion)
                .filter(
                    ModelVersion.architecture == dl["architecture"],
                    ModelVersion.version == "runtime_check",
                )
                .first()
            )
            if exists is None:
                db.add(
                    ModelVersion(
                        model_name=dl["architecture"],
                        version="runtime_check",
                        architecture=dl["architecture"],
                        status="available_untrained" if dl["pytorch_available"] else "unavailable_runtime",
                        notes=dl["note"],
                        metrics_json=dl,
                    )
                )
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    init_db()
    db = SessionLocal()
    try:
        added = seed_stations(db)
        init_data_source_statuses(db)
        logger.info("Database ready (%d new stations seeded).", added)
    finally:
        db.close()
    _register_dl_runtime_statuses()

    # Run initial live fetch & forecast generation in background so API serves immediately
    if settings.enable_live_fetch and settings.app_env != "test":
        threading.Thread(target=_bootstrap_background, daemon=True).start()

    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Coupled Weather–Chemistry Forecasting System for Urban Air Quality in Delhi NCR. "
        "Combines live atmospheric observations, a two-way radiative–PBL–chemistry coupling engine, "
        "chronological ML validation, interactive GIS layers, and plume dispersion modeling."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception("Unhandled exception on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error", "error": str(exc)})


# Register all routers
app.include_router(health.router)
app.include_router(dashboard.router)
app.include_router(observations.router)
app.include_router(weather.router)
app.include_router(forecast.router)
app.include_router(inversion.router)
app.include_router(satellite.router)
app.include_router(model_status.router)


@app.get("/")
def root():
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.websocket("/ws/live")
async def websocket_live(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                latest_aq = db.scalars(
                    select(AirQualityObservation).order_by(desc(AirQualityObservation.observed_at)).limit(1)
                ).first()
                payload = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "aqi": latest_aq.aqi if latest_aq else None,
                    "pm25": latest_aq.pm25 if latest_aq else None,
                    "pm10": latest_aq.pm10 if latest_aq else None,
                    "observed_at": latest_aq.observed_at.isoformat() if latest_aq else None,
                    "source": latest_aq.source if latest_aq else "none",
                }
            finally:
                db.close()
            await ws.send_json(payload)
            await asyncio.sleep(30)
    except WebSocketDisconnect:
        return
    except Exception:
        return
