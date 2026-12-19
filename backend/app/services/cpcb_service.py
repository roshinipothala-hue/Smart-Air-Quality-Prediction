"""CPCB (Central Pollution Control Board) adapter via official data.gov.in API.

Requires a free API key from https://data.gov.in set in CPCB_API_KEY.
When not configured, returns an explicit not_configured status without fabricating data.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class CPCBService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.cpcb_api_key.strip())

    def fetch_delhi_ncr_latest(self, limit: int = 200) -> dict[str, Any]:
        if not self.is_configured:
            return {
                "status": "not_configured",
                "records": [],
                "error": "CPCB_API_KEY not set. Register for a free key at https://data.gov.in and set CPCB_API_KEY in .env.",
            }
        params = {
            "api-key": self.settings.cpcb_api_key.strip(),
            "format": "json",
            "limit": limit,
            "filters[state]": "Delhi",
        }
        all_records: list[dict[str, Any]] = []
        errors: list[str] = []
        try:
            with httpx.Client(timeout=httpx.Timeout(18.0)) as client:
                for state in ("Delhi", "Uttar Pradesh", "Haryana"):
                    params["filters[state]"] = state
                    resp = client.get(self.settings.cpcb_api_url, params=params)
                    resp.raise_for_status()
                    data = resp.json()
                    recs = data.get("records", [])
                    all_records.extend(recs)
        except Exception as exc:
            logger.warning("CPCB API error: %s", exc)
            errors.append(str(exc))

        # Keep NCR cities only
        ncr_cities = {"delhi", "noida", "greater noida", "ghaziabad", "gurugram", "gurgaon", "faridabad"}
        filtered = [
            r for r in all_records if str(r.get("city", "")).strip().lower() in ncr_cities
        ]
        return {
            "status": "connected" if filtered else ("error" if errors else "empty"),
            "records": filtered,
            "error": "; ".join(errors) if errors else None,
        }
