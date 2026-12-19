from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app_name: str
    timestamp: datetime
    database: dict[str, Any]
    live_fetch_enabled: bool
    active_model: Optional[str] = None
    active_model_version: Optional[str] = None
    coupling_mode: str


class StationOut(BaseModel):
    id: int
    station_code: str
    name: str
    city: str
    state: str
    agency: str
    latitude: float
    longitude: float
    elevation_m: float
    station_type: str
    is_active: bool
    latest_observation: Optional[dict[str, Any]] = None


class ForecastGenerateRequest(BaseModel):
    station_code: Optional[str] = None
    start_date: Optional[str] = None
    enable_coupling: bool = True
    max_iterations: Optional[int] = Field(default=None, ge=1, le=10)


class TrainModelRequest(BaseModel):
    history_days: Optional[int] = Field(default=None, ge=7, le=180)
    include_deep_learning: bool = True


class InversionThresholdQuery(BaseModel):
    weak_threshold: float = 0.0
    moderate_threshold: float = 0.4
    strong_threshold: float = 0.9
