# Coupled Weather–Chemistry Forecasting System for Urban Air Quality (Delhi NCR)

A full-stack environmental intelligence platform modeling the **two-way interaction between atmospheric meteorology and chemical pollution** across Delhi NCR (Delhi, Noida, Greater Noida, Ghaziabad, Gurugram, Faridabad) with **72-hour hourly forecasting**, interactive GIS layers, temperature inversion monitoring, satellite fire plume dispersion, and strict chronological ML evaluation.

---

## Core Scientific Principles & Honesty Commitments

- **No fabricated observations**: Live data is fetched from real APIs (Open-Meteo Weather & CAMS Air Quality require no API key). Missing credentials (CPCB, NASA FIRMS VIIRS, IMD, Sentinel-5P, ERA5, WRF-Chem) are reported honestly as `not_configured` with setup hints.
- **No fabricated validation metrics**: Metrics (`MAE`, `RMSE`, `MBE`, `R²`, forecast skill vs. persistence) are computed strictly on chronological hold-out splits (70% train / 15% val / 15% test) with zero future leakage.
- **Physics-guided coupling vs. WRF-Chem**: When a `wrfout_d01_*` NetCDF file is not mounted, the platform runs a modular **physics-guided ML coupled approximation** and explicitly distinguishes it from an executed 3D WRF-Chem simulation.
- **Vertical atmospheric profiles**: Pressure-level temperatures (`950/925/850 hPa`) are combined with parameterized near-surface estimates and clearly marked as estimated rather than direct radiosonde soundings.
- **Plume attribution**: Satellite active fires, modeled Gaussian-advection plume footprints, and observed Delhi NCR PM2.5 are kept separate; detections do not imply proven causation.

---

## Architecture

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Leaflet (dark CARTO basemap), Lucide Icons
- **Backend**: Python, FastAPI, Pydantic v2, SQLAlchemy 2.0, WebSocket (`/ws/live`), REST APIs (`/api/*`)
- **Database**: PostgreSQL + PostGIS + optional TimescaleDB ([db/init.sql](db/init.sql)), with automatic local SQLite fallback when running without PostgreSQL
- **AI/ML**: Chronological baseline pipeline (`XGBoost` when installed, else `HistGradientBoostingRegressor`), modular PyTorch `ConvLSTM` and `SpatialGNN` architectures (honest runtime availability checks), physics consistency constraints
- **Atmospheric Coupling**: Iterative under-relaxed two-way Weather–Chemistry coupler (`backend/app/services/coupling_service.py`)
- **Dispersion**: Simplified Gaussian-advection plume model (`backend/app/services/dispersion_service.py`)
- **Deployment**: Docker Compose (`db`, `backend`, `frontend`)

---

## Quick Start (Docker Compose — PostgreSQL + PostGIS)

```bash
cp .env.example .env
# Optionally populate CPCB_API_KEY, NASA_FIRMS_MAP_KEY, IMD_API_URL, WRF_CHEM_OUTPUT_PATH
docker compose up --build
```

- Frontend UI: `http://localhost:3000`
- FastAPI Backend & Swagger Docs: `http://localhost:8000/docs`
- PostgreSQL + PostGIS: `localhost:5432`

---

## Quick Start (Local Development — SQLite Fallback)

### 1. Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. On startup, the backend seeds **25 verified Delhi NCR monitoring stations**, fetches live Open-Meteo weather + pressure levels + CAMS air quality, and generates the initial 72-hour coupled forecast automatically.

---

## Application Pages

1. **Main Dashboard** — Current AQI, PM2.5, PM10, NOx, O₃, weather, PBL height, inversion strength, 72h forecast charts with confidence intervals, timestamps, and model status.
2. **72-Hour Forecast** — Station & date selectors, pollutant switcher, 0–24/24–48/48–72h summary cards, observed vs. predicted overlay, hourly table, CSV download.
3. **Interactive GIS Map** — Leaflet map across Delhi, Noida, Greater Noida, Ghaziabad, Gurugram, Faridabad with toggleable station, PM2.5/PM10 field, wind vector, temperature, PBL height, transport corridor, and VIIRS fire layers.
4. **Weather–Chemistry Interaction** — Interactive clickable two-way feedback diagram, convergence trace, what-if scenario simulator, and 72h ΔPM2.5 / ΔPBL / ΔSolar time series.
5. **Inversion Monitor** — Vertical temperature profile, configurable Weak/Moderate/Strong lapse-rate thresholds, bulk Richardson number, stability class, accumulation index, and history chart.
6. **Stubble-Burning Plume Dispersion** — Live VIIRS fire hotspots (when `NASA_FIRMS_MAP_KEY` is configured), Gaussian-advection plume cones, upwind synoptic corridor, FRP/ETA list, and attribution disclaimer.
7. **Model Performance & Validation** — Chronological hold-out metrics (`MAE`, `RMSE`, `MBE`, `R²`, skill vs. persistence) across 24/48/72h horizons and inversion vs. normal weather regimes, plus actual-vs-predicted scatter plot.
8. **Data & System Status** — External API health, error messages, config hints, DB dialect/PostGIS status, PyTorch ConvLSTM/GNN runtime check, WRF-Chem status, and async job triggers.

---

## Key REST Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Service, DB, and active model health |
| GET | `/api/dashboard` | KPIs, timestamps, 72h forecast, and recent observations |
| GET | `/api/stations` | Verified Delhi NCR monitoring stations & latest obs |
| GET | `/api/observations` | Hourly historical pollutant & weather observations |
| GET | `/api/weather/current` | Current meteorology & boundary layer state |
| GET | `/api/weather/forecast` | 72h coupled meteorological forecast |
| GET | `/api/forecast/72h` | Hourly 72h pollutant forecast (`?format=csv` supported) |
| GET | `/api/forecast/pollutants` | Single-pollutant uncertainty series |
| GET | `/api/inversion/current` | Vertical profile & configurable inversion classification |
| GET | `/api/inversion/history` | Inversion strength & accumulation time series |
| GET | `/api/satellite/fires` | NASA FIRMS VIIRS fire detections (honest status when unset) |
| GET | `/api/dispersion/plume` | Gaussian-advection plume dispersion & exposure index |
| GET | `/api/gis/air-quality` | Geo-station & fire payloads for GIS map layers |
| GET | `/api/coupling/current` | Live two-way coupling state & forecast deltas |
| POST | `/api/coupling/simulate` | Interactive what-if coupling solver |
| GET | `/api/validation/metrics` | Chronological hold-out metrics & scatter samples |
| GET | `/api/model/status` | Data sources, model registry, DL runtime & recent jobs |
| POST | `/api/model/train` | Async background chronological training & evaluation |
| POST | `/api/forecast/generate` | Async background 72h coupled forecast generation |
| POST | `/api/data/refresh` | Async live data ingestion + forecast refresh |
| WS | `/ws/live` | Periodic live station AQI/PM2.5 stream |

---

## Running Tests

```bash
cd backend
pytest -v
```
