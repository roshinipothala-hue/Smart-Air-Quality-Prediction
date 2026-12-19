"""IMD (India Meteorological Department) optional adapter."""
from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings


class IMDService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.imd_api_url.strip())

    def fetch_status(self) -> dict[str, Any]:
        if not self.is_configured:
            return {
                "status": "not_configured",
                "error": "IMD_API_URL not configured. Institutional IMD access or Mausam feed URL can be supplied in .env.",
            }
        try:
            headers = {}
            if self.settings.imd_api_key:
                headers["Authorization"] = f"Bearer {self.settings.imd_api_key}"
            with httpx.Client(timeout=httpx.Timeout(12.0)) as client:
                resp = client.get(self.settings.imd_api_url, headers=headers)
                resp.raise_for_status()
            return {"status": "connected", "error": None}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}
