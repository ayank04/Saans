# SAANS — Final MVP Completion Report

**Completion Date:** 1 December 2026, 23:31 IST  
**Platform:** SAANS — Hyperlocal Air-Quality Intelligence for Bengaluru  
**Stack:** Python 3.12 + FastAPI + SQLAlchemy + Supabase PostgreSQL 17.11 / PostGIS 3.3 | React 19 + TypeScript + Vite + Chart.js + Leaflet

---

## 1. Executive Summary

SAANS has been upgraded from an early scaffold with demonstration-only UI pages into a cohesive, database-backed, scientifically transparent full-stack MVP. All eight application pages are wired to live FastAPI endpoints backed by Supabase PostgreSQL/PostGIS and external data pipelines (CPCB / `data.gov.in` and Open-Meteo Air Quality & Weather), and have been verified end-to-end in a real headless Chromium browser (`Chrome.exe` via Playwright).

Key scientific and engineering milestones achieved:
- **Live CPCB Ground Telemetry & Ingestion:** 12 active Bengaluru monitoring stations and **1,921** historical + live station measurements persisted in PostGIS, refreshed up to `2026-12-01T16:30:00Z` (22:00 IST) with `fresh` status (`~1.3h` old at final QA).
- **CPCB NAQI CO Sub-Index Conversion Fix:** Resolved an upstream `data.gov.in` unit anomaly where Carbon Monoxide (`CO`) `avg_value` values (`11–101`) are published on the 0–500 CPCB AQI sub-index scale rather than raw $\text{mg/m}^3$ concentrations. Implemented `sub_index_to_concentration()` and `normalize_co_reading()` in `backend/app/services/aqi_engine.py` to convert `data.gov.in` CO sub-indices (`> 10`) into official CPCB $\text{mg/m}^3$ equivalents (e.g., `41.12 -> 0.82 mg/m³`, sub-index `41`), so CO participates accurately in NAQI (`133 Moderate`, driven by `PM2.5`), Map Explorer (`CO` filter chip), and CPCB NAAQS charts rather than being silently dropped or causing false `470 Severe` spikes.
- **Open-Meteo Forecasts & Meteorology Integration:** Live 5-day (120-hour) hourly CAMS/Open-Meteo air-quality forecasts (**1,440** rows persisted in `cams_forecast_data`) and meteorological context (`weather_observations`, **3** snapshots including boundary layer height) are operational and strictly isolated from CPCB ground observations.
- **Rule-Based Environmental & Health Intelligence:** Replaced static causal breakdowns and hardcoded October 2026 dates with dynamic physical dispersion analysis (Ventilation Coefficient $V_c = \text{wind speed} \times \text{boundary layer height}$, $\text{PM}_{2.5}/\text{PM}_{10}$ ratios, diurnal IST windows) and CPCB-calibrated dynamic health advisories.
- **Transparent Spatial & Citizen Reporting MVPs:** Built honest nearest-station spatial coverage & gap analysis (`GET /api/v1/wards/coverage`), corridor comparison (`GET /api/v1/routes/compare`), and PostGIS-persisted citizen pollution reporting (`POST /api/v1/reports` & `GET /api/v1/reports`) without fabricating 198-ward Kriging outputs or unconfigured photo storage.
- **Verification:** **48/48** backend pytest tests pass, `oxlint` reports **0 errors** (10 pre-existing effect warnings), `tsc -b && vite build` succeeds cleanly, **14/14** live HTTP GET endpoints returned `200`, and real headless Chrome browser QA passed across all **8** routes (`0` console errors, `0` page errors, `0` failed API calls, desktop + mobile responsive layouts verified, and full POST -> browser reload persistence verified on Citizen Reports).

---

## 2. Final Architecture

```text
+-------------------------------------------------------------------------+
|                       Frontend (React + TypeScript + Vite)              |
|  App.tsx -> AppSidebar + AppHeader (Live Search, Freshness, Provenance) |
|  8 Pages: Overview | Map Explorer | Ward Coverage | Forecasts           |
|           Why Is Air Bad? | Health Alerts | Clean Routes | Reports      |
|  Typed Client: frontend/src/services/api.ts                             |
+------------------------------------+------------------------------------+
                                     | HTTP/JSON (CORS)
                                     v
+-------------------------------------------------------------------------+
|                       Backend (FastAPI + SQLAlchemy)                    |
|  /api/v1/stations (+ /timeseries) | /api/v1/overview/summary            |
|  /api/v1/forecasts/hourly         | /api/v1/weather/current             |
|  /api/v1/intelligence/analysis    | /api/v1/health/advisories           |
|  /api/v1/wards/coverage           | /api/v1/routes/compare              |
|  /api/v1/reports (GET, POST)      | /api/v1/ingestion/(status,trigger)  |
|  Services: aqi_engine.py | open_meteo_service.py | ingestion_service.py |
+--------------------+------------------------------------+---------------+
                     |                                    |
                     v                                    v
+------------------------------------+   +--------------------------------+
|   Supabase PostgreSQL 17.11 +      |   |       External Sources         |
|   PostGIS 3.3 (SRID 4326)          |   | - CPCB / data.gov.in (Live)    |
| - monitoring_stations (12)         |   | - Open-Meteo AQ / CAMS (Live)  |
| - station_measurements (1,921)     |   | - Open-Meteo Weather (Live)    |
| - cams_forecast_data (1,440)       |   | - OpenAQ v3 (Key Missing)      |
| - weather_observations (3)         |   +--------------------------------+
| - pollution_reports (PostGIS)      |
| - ingestion_runs (91)              |
+------------------------------------+
```

---

## 3. Feature & Eight-Page Status Matrix

| Feature | Status | Data Source | Verified |
| :--- | :--- | :--- | :--- |
| **Overview** | **Implemented & Verified** | Live Supabase PostGIS (`monitoring_stations`, `station_measurements`), Open-Meteo (`cams_forecast_data`, `weather_observations`), CPCB NAQI Engine | Headless Chrome QA (`3` Chart.js canvases, Leaflet mini-map `12` features, NAQI `133 Moderate`, `CO` included), backend tests, HTTP `200` |
| **Map Explorer** | **Implemented & Verified** | Live Supabase PostGIS (`/api/v1/stations`) + Open-Meteo city weather (`/api/v1/weather/current`) | Headless Chrome QA (Leaflet `55` tiles, `12` markers, `CO` chip filtering to `11` stations, Silk Board selection AQI `217 Poor` & `1.0 mg/m³` CO, modal inspection), HTTP `200` |
| **Ward Intelligence** | **Partially Implemented (Browser Verified)** | Live station coverage & Haversine gap analysis (`/api/v1/wards/coverage`); `0` BBMP ward polygons loaded (`wards` empty, Kriging not implemented) | Headless Chrome QA (`Leaflet` `3 km` buffers & `28` features rendered with honest limitation banner), unit tests; BBMP GeoJSON + Kriging deferred |
| **Forecasts** | **Implemented & Verified** | Live Open-Meteo Air Quality (CAMS) & Weather (`/api/v1/forecasts/hourly`), persisted in `cams_forecast_data` (raw NWP, no ML correction) | Headless Chrome QA (`Chart.js` canvas rendered, `5 Days (120h)` + `PM2.5` toggle interactive, `MODELLED` provenance verified), HTTP `200` |
| **Why Is The Air Bad?** | **Implemented & Verified** | Rule-based physics combining CPCB measurements + Open-Meteo weather/BLH (`/api/v1/intelligence/analysis`) | Headless Chrome QA (`1,566.7 m²/s` Ventilation Coefficient, `0.78` PM2.5/PM10 ratio, nocturnal IST window rendered), unit tests, HTTP `200` |
| **Health Alerts** | **Implemented & Verified** | Dynamic CPCB NAQI & NAAQS threshold checks (`/api/v1/health/advisories`) | Headless Chrome QA (`NAQI 133 • Moderate`, dynamic risk groups & diurnal activity windows rendered), stale-warning unit test, HTTP `200` |
| **Clean Routes** | **Partially Implemented (Browser Verified)** | Geodesic hub corridor approximations paired with nearby CPCB stations (`/api/v1/routes/compare`); no OSRM/Mapbox routing engine | Headless Chrome QA (`Silk Board → Hebbal` updated interactively to `Koramangala → Whitefield`, Leaflet routes/markers rendered); street-level routing deferred |
| **Citizen Reports** | **Implemented & Verified** | Real PostGIS persistence (`pollution_reports`) via `GET/POST /api/v1/reports`; photo storage not configured | Headless Chrome QA (modal submit `POST` -> DOM display -> full browser reload persistence verified with `[QA-TEST]` row #2, cleaned up afterward), unit tests |
| **Automated Ingestion** | **Implemented (On-Demand Verified)** | CPCB (`data.gov.in`) + Open-Meteo Weather/Forecasts via `scheduler.py` & `scripts/run_scheduler.py` | `--run-once` live cycle + advisory lock/retry unit tests verified; no standalone background scheduler daemon currently running |

---

## 4. Backend APIs Implemented

| Endpoint | Method | Router File | Purpose |
| :--- | :--- | :--- | :--- |
| `/` & `/health` | `GET` | `backend/app/main.py` | Service metadata and liveness check |
| `/api/v1/stations` | `GET` | `backend/app/api/v1/stations.py` | Active stations with WGS84 coordinates, normalized pollutants (including CPCB CO sub-index conversion), and validated per-station NAQI |
| `/api/v1/stations/{station_id}` | `GET` | `backend/app/api/v1/stations.py` | Single station detail |
| `/api/v1/stations/timeseries` | `GET` | `backend/app/api/v1/stations.py` | Historical measurements with `hourly` or `raw` aggregation, pollutant/station filtering, explicit empty explanation |
| `/api/v1/overview/summary` | `GET` | `backend/app/api/v1/overview.py` | Citywide reporting station counts, latest-cycle PM2.5/PM10 means, CPCB NAQI across 7 pollutants, dominant pollutant, freshness status |
| `/api/v1/ingestion/status` | `GET` | `backend/app/api/v1/ingestion.py` | Observation age, staleness status, and latest scheduler run audit |
| `/api/v1/ingestion/trigger` | `POST` | `backend/app/api/v1/ingestion.py` | On-demand CPCB ingestion protected by in-process + PostgreSQL advisory locks |
| `/api/v1/forecasts/hourly` | `GET` | `backend/app/api/v1/forecasts.py` | Open-Meteo/CAMS hourly forecasts (24h–120h) persisted to `cams_forecast_data` |
| `/api/v1/weather/current` | `GET` | `backend/app/api/v1/forecasts.py` | Current Bengaluru weather + boundary layer height from Open-Meteo (`weather_observations`) |
| `/api/v1/intelligence/analysis` | `GET` | `backend/app/api/v1/intelligence.py` | Ventilation coefficient, PM2.5/PM10 ratio, diurnal window, rule-based attribution |
| `/api/v1/health/advisories` | `GET` | `backend/app/api/v1/intelligence.py` | Dynamic CPCB category advisories, NAAQS warnings (including CO `2.0 mg/m³` check), freshness alerts |
| `/api/v1/wards/coverage` | `GET` | `backend/app/api/v1/spatial.py` | Ward polygon status, nearest-neighbor station spacing, spatial coverage gaps |
| `/api/v1/routes/compare` | `GET` | `backend/app/api/v1/spatial.py` | Corridor comparison against nearby measured CPCB stations within 4.5 km |
| `/api/v1/reports` | `GET`, `POST` | `backend/app/api/v1/reports.py` | List and persist citizen pollution reports in PostGIS (`pollution_reports`) |

---

## 5. Database Tables Used

Verified via `backend/scripts/inspect_db_data.py` on 1 December 2026:
- **Actively Populated & Queried:**
  - `monitoring_stations`: **12** Bengaluru CPCB/KSPCB stations (SRID 4326 `POINT` with GiST index)
  - `station_measurements`: **1,921** observations (`2026-10-13T15:30:00Z` to `2026-12-01T16:30:00Z`)
  - `pollutants`: **7** standard parameters (`PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, `NH3`)
  - `weather_observations`: **3** Open-Meteo meteorological snapshots
  - `cams_forecast_data`: **1,440** Open-Meteo/CAMS hourly forecast points
  - `ingestion_runs`: **91** ingestion audit rows
  - `pollution_reports`: Active PostGIS table wired to `GET/POST /api/v1/reports` (`0` rows after `[QA-TEST]` cleanup)
- **Schema Present, Unpopulated (Deferred Features):**
  - `wards` (`0` rows — no official BBMP GeoJSON in repository)
  - `spatial_grid` (`0` rows) & `kriging_predictions` (`0` rows)
  - `aqi_observations` (`0` rows — NAQI is computed dynamically in `aqi_engine.py`)
  - `forecast_corrections` (`0` rows — XGBoost not trained)
  - `satellite_no2_observations` (`0` rows) & `fire_hotspots` (`0` rows)

---

## 6. External Data Sources Integrated

| Source | Role | Current Status | Notes |
| :--- | :--- | :--- | :--- |
| **CPCB / data.gov.in** | Ground-station air-quality measurements | **Operational (Intermittent Upstream)** | Persisted 80 records (65 accepted) in Dec 1 run `#90`; a bounded 45s live check at `23:14 IST` timed out (`ReadTimeout`), confirming late-night `api.data.gov.in` intermittency. CO sub-index values are normalized via CPCB breakpoints. |
| **Open-Meteo Air Quality** | Regional CAMS modelled forecasts (120h) | **Operational** | No API key required; serves hourly `pm2_5`, `pm10`, `no2`, `so2`, `o3`, `co` (converted from $\mu\text{g/m}^3$ to $\text{mg/m}^3$). |
| **Open-Meteo Weather** | Meteorological analysis & boundary layer height | **Operational** | No API key required; provides temperature, RH, surface pressure, wind speed/direction, and `boundary_layer_height`. |
| **OpenAQ v3** | Supplemental ground monitoring | **Inactive** | Fetcher and normalizer implemented, but `OPENAQ_API_KEY` is missing from `.env` (returns HTTP 401). |

---

## 7. Data Classification (Measured vs Modelled vs Derived vs Estimated)

1. **Measured:** CPCB/KSPCB station coordinates, individual pollutant readings (`PM2.5`, `PM10`, `NO2`, `SO2`, `O3`, `NH3`, plus normalized CPCB `CO` concentration equivalents), and raw station timeseries (`station_measurements`).
2. **Modelled:** Open-Meteo Air Quality hourly projections (`cams_forecast_data`), Open-Meteo Weather observations (`weather_observations`), and `boundary_layer_height`.
3. **Derived:** Indian CPCB NAQI values and sub-indices (`aqi_engine.py`), citywide arithmetic means, hourly timeseries averages, pollutant-to-NAAQS ratios, $\text{PM}_{2.5}/\text{PM}_{10}$ ratio, and physical Ventilation Coefficient ($V_c$).
4. **Estimated:** Geodesic nearest-neighbor station spacing, Bengaluru coverage gaps, and Clean Routes corridor distances/travel times (using `1.25x` geodesic factor and `22 km/h` urban speed average).
5. **User-Submitted:** Citizen pollution reports in `pollution_reports` (explicitly marked `pending` / unverified).
6. **Simulated:** `frontend/src/data/demoData.ts` retains color/category helper functions (`getAqiCategoryColor`, `getAqiCategoryBg`); **no live dashboard page silently falls back to simulated data.**

---

## 8. Automated Ingestion Status

- `backend/app/scheduler.py` (`CPCBIngestionScheduler`) and `backend/scripts/run_scheduler.py` support a 15-minute (`900s`) polling loop with:
  - Bounded retries (`CPCB_MAX_RETRIES=3`, exponential backoff `CPCB_RETRY_BACKOFF_SECONDS=2.0`)
  - In-process `asyncio.Lock` + PostgreSQL session advisory lock (`CPCB_ADVISORY_LOCK_ID = 84729103`)
  - Isolated Open-Meteo weather & forecast refresh after each CPCB cycle
  - Automatic cleanup of orphaned `running` rows in `ingestion_runs` older than 15 minutes
- **Execution Status:** Verified via `--run-once`; currently **no persistent background scheduler daemon is running** (`ENABLE_EMBEDDED_SCHEDULER=False` in `config.py`). Launch `.\venv\Scripts\python scripts/run_scheduler.py` in a separate terminal during live demos if `data.gov.in` is responsive.

---

## 9. Testing Results

### Backend (`pytest`)
Command: `cd backend && .\venv\Scripts\python -m pytest -v`
- **Result:** **48 passed, 0 failed, 0 skipped** in `1.56s`.
- Includes unit and API integration tests for `stations`, `overview` (including `test_overview_summary_cpcb_co_subindex_conversion` and `test_overview_summary_database_error`), `timeseries`, `forecasts`, `weather`, `intelligence`, `health`, `wards`, `routes`, `reports`, `ingestion`, `cpcb`, `open_meteo`, `openaq`, and `scheduler_and_freshness`.

### Frontend (`oxlint` & `tsc -b && vite build`)
- `npm run lint` (`oxlint`): **0 errors, 10 warnings** (`react(set-state-in-effect)` on initial-load `useEffect` data loaders; `58–60ms`).
- `npm run build` (`tsc -b && vite build`): **Passed** (`dist/index.html 1.05 kB`, CSS `23.94 kB`, JS `731.50 kB`, built in `394ms`).

### Live End-to-End HTTP Endpoints
Verified against live FastAPI (`http://127.0.0.1:8000`) and Vite (`http://127.0.0.1:5173`):
- `GET /` -> `200` (`{"service": "SAANS Hyperlocal Air Intelligence API", "status": "online", ...}`)
- `GET /health` -> `200` (`{"status": "ok", "service": "saans-backend"}`)
- `GET /api/v1/stations` -> `200` (`12` stations)
- `GET /api/v1/stations/Silk%20Board,%20Bengaluru%20-%20KSPCB` -> `200` (`aqi: 217`, `CO: 1.0 mg/m³`)
- `GET /api/v1/stations/timeseries?pollutant=PM2.5&hours=24` -> `200`
- `GET /api/v1/overview/summary` -> `200` (`citywide_aqi: 133`, `Moderate`, `PM2.5` dominant, `CO: 0.82 mg/m³`)
- `GET /api/v1/forecasts/hourly?hours=72` -> `200`
- `GET /api/v1/weather/current` -> `200`
- `GET /api/v1/intelligence/analysis` -> `200`
- `GET /api/v1/health/advisories` -> `200`
- `GET /api/v1/wards/coverage` -> `200`
- `GET /api/v1/routes/compare?origin=Silk%20Board&destination=Hebbal` -> `200`
- `GET /api/v1/reports` -> `200`
- `GET /api/v1/ingestion/status` -> `200`

---

## 10. Browser Verification Results

- **Primary Chrome DevTools MCP (`chrome_devtools`):** Unavailable due to missing `DevToolsActivePort` on the host Windows profile.
- **Alternative Real Browser QA (Playwright + `C:\Program Files\Google\Chrome\Application\chrome.exe` headless against `http://127.0.0.1:5173/`):** **Executed & Passed.**
  - **All 8 Pages Loaded Cleanly:** Non-empty rendered content (`759–3,637` chars across routes), **0 console errors**, **0 uncaught page errors**, **0 failed HTTP requests (>= 400)**.
  - **Charts & Maps Rendered:**
    - `Overview`: `3` Chart.js `<canvas>` elements + `1` Leaflet container (`15` OSM tiles, `12` station markers).
    - `Air Quality Map`: `1` Leaflet container (`55` OSM tiles, `12` markers), `CO` filter chip added & verified (`11` matching stations), Silk Board selection (`217`, `1.0 mg/m³ CO`) & Station Detail modal verified.
    - `Ward Intelligence`: `1` Leaflet container (`9` OSM tiles, `28` buffer/gap features).
    - `Forecasts`: `1` Chart.js `<canvas>` rendered; `5 Days (120h)` heading & `PM2.5 (µg/m³)` metric selection verified.
    - `Why Is the Air Bad?`: `1,566.7 m²/s` Ventilation Coefficient & `0.78` PM2.5/PM10 ratio rendered cleanly.
    - `Health Alerts`: `NAQI 133 • Moderate` advisory cards & activity windows rendered cleanly.
    - `Clean Routes`: `1` Leaflet container (`9` tiles, `14` features); Origin/Destination dropdown change verified updating route cards (`Direct Corridor (Silk Board → Hebbal)` -> `Direct Corridor (Koramangala → Whitefield)` / `Alternate via Silk Board`).
    - `Citizen Reports`: `1` Leaflet container (`15` tiles); submitted `[QA-TEST]` modal report, verified `POST` + DOM display, verified persistence across `page.reload()`, and deleted temporary QA row (`#2`) leaving `0` rows.
  - **Responsive Layout:** `horizontal_overflow: false` across all 8 pages on desktop (`1440x900`) and mobile (`390x844`), with mobile hamburger navigation drawer (`aria-label="Open mobile navigation menu"`) verified openable.

---

## 11. Known Limitations

1. **No Official BBMP 198-Ward GeoJSON / Kriging:** `wards`, `spatial_grid`, and `kriging_predictions` remain empty; Ward Intelligence shows real station coverage and spatial gaps instead.
2. **No Street-Network Routing Provider:** Clean Routes uses geodesic hub approximations (`1.25x` tortuosity, `22 km/h` average speed) and nearby station averages within 4.5 km rather than an external OSRM/Mapbox routing engine.
3. **No ML Bias Correction or Image Classifier:** `ml/` remains empty; Forecasts display raw Open-Meteo/CAMS modelled outputs, and Citizen Reports do not support photo uploads or CNN tagging.
4. **CPCB `data.gov.in` Upstream Variability & CO Scale:** `api.data.gov.in` can time out or return 0 records during late-night windows, and publishes CO `avg_value` on the 0–500 AQI sub-index scale (resolved in `aqi_engine.py` via inverse breakpoint conversion for values `> 10`).
5. **OpenAQ Disabled:** `OPENAQ_API_KEY` is not configured in `.env`.
6. **Windows `localhost` vs `127.0.0.1` Latency Note:** When frontend uses `http://localhost:8000` while Uvicorn binds IPv4 `127.0.0.1`, Chrome may attempt IPv6 `::1` first (~1–2s fallback per cold connection). Binding `--host localhost` or setting `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1` eliminates that loopback delay.

---

## 12. Remaining Production Requirements

1. **Deploy Persistent Background Worker:** Run `scripts/run_scheduler.py` as a dedicated background worker separate from web workers for continuous 15-minute CPCB + Open-Meteo refreshes.
2. **Load Official BBMP Ward Boundaries & PyKrige (Milestone 3):** Seed `data/external/bbmp_wards.geojson` into `wards` and implement `PyKrige` over `spatial_grid` in projected CRS `EPSG:32643`.
3. **Add `OPENAQ_API_KEY` (Optional):** Provide supplemental ground coverage for underserved Bengaluru corridors (Whitefield, Electronic City).
4. **Configure Object Storage & Routing API (Future Milestones):** Add S3/Supabase Storage for citizen report photos and OSRM/Mapbox for road-network routing.
5. **Train ML Bias-Correction & Image Tagging (`ml/`):** Calibrate regional CAMS forecasts using historical CPCB + weather pairs in `station_measurements`/`weather_observations` -> `forecast_corrections`.

---

## 13. Exact Commands to Start Backend, Frontend, and Scheduler

All commands assume working directory `c:\Users\ayank\Coding\projects\Saans`:

### 1. Start FastAPI Backend
```powershell
cd backend
.\venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*(API docs at `http://127.0.0.1:8000/docs`, health at `http://127.0.0.1:8000/health`)*

### 2. Start React + Vite Frontend
```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```
*(Application UI at `http://127.0.0.1:5173/`)*

### 3. Start Standalone 15-Minute Ingestion Scheduler
```powershell
cd backend
.\venv\Scripts\python scripts/run_scheduler.py
```
*(To execute a single immediate ingestion cycle and exit: `.\venv\Scripts\python scripts/run_scheduler.py --run-once`)*
