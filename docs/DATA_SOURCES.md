# Data Sources & Configuration Guide

| Source | Required Env Variable(s) | Free Registration | Current Fallback |
|---|---|---|---|
| **Open-Meteo Weather & Pressure Levels** | None | Not required | Active by default |
| **Open-Meteo / CAMS Air Quality** | None | Not required | Active by default |
| **CPCB CAAQMS** | `CPCB_API_KEY`, `CPCB_RESOURCE_ID` | [data.gov.in](https://data.gov.in) | Reported `not_configured`; CAMS gridded used |
| **NASA FIRMS VIIRS Active Fires** | `NASA_FIRMS_MAP_KEY` | [firms.modaps.eosdis.nasa.gov](https://firms.modaps.eosdis.nasa.gov/api/area/) | Reported `not_configured`; 0 fires shown |
| **IMD Feed** | `IMD_API_URL`, `IMD_API_KEY` | Institutional | Reported `not_configured` |
| **MODIS AOD / Sentinel-5P** | `EARTHDATA_TOKEN` / `COPERNICUS_CLIENT_*` | NASA Earthdata / Copernicus | CAMS AOD used where available |
| **ERA5 Reanalysis** | `CDSAPI_KEY`, `CDSAPI_URL` | [cds.climate.copernicus.eu](https://cds.climate.copernicus.eu) | Open-Meteo Archive used for ML training |
| **WRF-Chem NetCDF Output** | `WRF_CHEM_ENABLED=true`, `WRF_CHEM_OUTPUT_PATH` | Local simulation | Physics-guided ML approximation |
