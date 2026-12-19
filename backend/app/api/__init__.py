"""FastAPI REST API route modules."""
from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any

_jobs_lock = threading.Lock()
JOBS: dict[str, dict[str, Any]] = {}


def create_job(kind: str) -> str:
    job_id = f"{kind}_{uuid.uuid4().hex[:8]}"
    with _jobs_lock:
        JOBS[job_id] = {
            "job_id": job_id,
            "kind": kind,
            "status": "running",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "finished_at": None,
            "result": None,
            "error": None,
        }
    return job_id


def complete_job(job_id: str, result: Any = None, error: str | None = None) -> None:
    with _jobs_lock:
        if job_id in JOBS:
            JOBS[job_id]["status"] = "failed" if error else "completed"
            JOBS[job_id]["finished_at"] = datetime.now(timezone.utc).isoformat()
            JOBS[job_id]["result"] = result
            JOBS[job_id]["error"] = error


def get_job(job_id: str) -> dict[str, Any] | None:
    with _jobs_lock:
        return JOBS.get(job_id)


def list_jobs(limit: int = 12) -> list[dict[str, Any]]:
    with _jobs_lock:
        return list(reversed(list(JOBS.values())))[:limit]
