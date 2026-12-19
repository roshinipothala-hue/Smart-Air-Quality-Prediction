from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Delhi NCR Coupled Weather-Chemistry Forecasting System"
    log_level: str = "INFO"
    timezone: str = "Asia/Kolkata"
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    database_url: str = "sqlite:///./data/air_quality.db"

    # Open-Meteo (free, no API key required)
    open_meteo_weather_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_aq_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality"
    open_meteo_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    enable_live_fetch: bool = True

    # CPCB via data.gov.in
    cpcb_api_key: str = ""
    cpcb_resource_id: str = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
    cpcb_api_url: str = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"

    # NASA FIRMS VIIRS Active Fires
    nasa_firms_map_key: str = ""
    nasa_firms_base_url: str = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    nasa_firms_source: str = "VIIRS_SNPP_NRT"

    # Optional IMD / Earthdata / Copernicus / ERA5
    imd_api_url: str = ""
    imd_api_key: str = ""
    earthdata_token: str = ""
    copernicus_client_id: str = ""
    copernicus_client_secret: str = ""
    cdsapi_url: str = "https://cds.climate.copernicus.eu/api"
    cdsapi_key: str = ""

    # WRF-Chem NetCDF output path
    wrf_chem_output_path: str = ""
    wrf_chem_enabled: bool = False

    # Directories
    model_artifacts_dir: str = "./data/models"
    cache_dir: str = "./data/cache"

    # Physics & coupling thresholds (configurable)
    coupling_max_iterations: int = 4
    coupling_convergence_tol: float = 0.5
    inversion_weak_threshold_c_per_100m: float = 0.0
    inversion_moderate_threshold_c_per_100m: float = 0.4
    inversion_strong_threshold_c_per_100m: float = 0.9

    # ML parameters
    history_days_for_training: int = 45
    forecast_horizon_hours: int = 72

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        Path("./data").mkdir(parents=True, exist_ok=True)
        Path(self.model_artifacts_dir).mkdir(parents=True, exist_ok=True)
        Path(self.cache_dir).mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
