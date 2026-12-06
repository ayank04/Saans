# SAANS — Final Comprehensive Website & Live Data Audit Report

**Audit Date (UTC):** `2026-12-06T06:45:00Z` (`2026-12-06 12:15 IST`)  
**Audited Environment:** Local Vite Frontend (`http://127.0.0.1:5173`) + Local FastAPI Backend (`http://127.0.0.1:8000`) + Supabase PostgreSQL/PostGIS (`alembic_version = e7f2c9a1d412 (head)`)  
**Verdict:** **DEMO READY WITH DISCLOSED LIMITATIONS** *(Verified for live Supabase-backed local demonstration; unattended cloud production deployment is NOT yet active/verified.)*

---

## 1. Executive Summary

SAANS (Hyperlocal Air Intelligence Platform for Bengaluru) was audited end-to-end across all eight frontend routes (Desktop `1440×900` and Mobile `390×844`), all `16` FastAPI endpoints, `16` Supabase PostgreSQL/PostGIS tables, all three external telemetry feeds (`CPCB / data.gov.in`, `Open-Meteo`, `OpenAQ v3`), background scheduler state, and cloud deployment targets.

The core application experience, scientific provenance separation (`cpcb_subindex` vs `modelled_concentration` vs `openaq_concentration`), chart/map rendering, citizen report persistence, and CPCB NAQI integrity work reliably. During the audit, **two reproducible frontend bugs** were identified and fixed cleanly (OpenAQ marker leakage on `CleanRoutesPage` and missing stale-baseline warning banner on `WhyIsTheAirBadPage`), while **critical operational/deployment gaps** were documented: the local embedded scheduler was inactive (`ENABLE_EMBEDDED_SCHEDULER=False`), leaving CPCB telemetry 110.15h outdated until manual `Sync Now` ran during QA, and `saans-api.onrender.com` (referenced in `frontend/.env.example`) currently serves an incompatible API schema (`404` on all SAANS `/api/v1/*` routes).

---

## 2. Overall Readiness Verdict

**Verdict:** **`DEMO READY WITH DISCLOSED LIMITATIONS`**

- **Why not `DEMO READY` without caveats:**
  1. Embedded periodic ingestion scheduler is disabled by default (`ENABLE_EMBEDDED_SCHEDULER=False`) and unset in `.env`, requiring manual `Sync Now` or external cron unless explicitly enabled.
  2. Remote deployment URL in `frontend/.env.example` (`https://saans-api.onrender.com/api/v1`) returns `404 Not Found` on all SAANS routes (serves an unrelated Phase-8 `/api/health` schema), and recent local code/migrations are not yet pushed/deployed to Render or Vercel.
  3. Upstream provider coverage gaps remain: `4` of `12` CPCB stations (`Hombegowda Nagar`, `Kasturi Nagar`, `Peenya`, `Sanegurava Halli`) were absent in live `data.gov.in` responses; OpenAQ CPCB CO sensors report `< 3 ppb` (`parameter.id=102`, flagged without conversion); `Bellandur` PM2.5 is `8,664.60h` (`Outdated`, Dec 2025); `Koramangala` AirGradient metadata carries owner `"Bangalore - Koramangala Indoor"`.
- **Why not `NOT DEMO READY`:**
  - All `8` pages, `16` API routes, DB migrations, post-sync live CPCB ingestion (`1.24h` old, `Fresh`), Open-Meteo forecasts/weather, OpenAQ provenance isolation, and `226` backend tests + frontend lint/build pass with `0` console/page errors and `0` horizontal overflow on desktop and mobile.

---

## 3. Eight Website Pages Audit Summary

*(Full per-component & interaction breakdown in [SAANS_COMPONENT_CHECKLIST.md](file:///c:/Users/ayank/Coding/projects/Saans/SAANS_COMPONENT_CHECKLIST.md).)*

| # | Page | Status | Evidence & Notes |
| --- | --- | --- | --- |
| 1 | **Overview Dashboard** | **PASS** | Displays Citywide CPCB NAQI (`92` post-sync, `Satisfactory`, `PM10`, `cpcb_subindex`), station coverage (`8/12` reporting + OpenAQ `2 community, 14 CPCB mirrors`), Leaflet map (`16 Physical Sites (28 Feeds)`), `AqiTrendChart`, `PollutantComparisonChart`, `ForecastChart`, `IntelligencePanel`, `Sync Now` (verified live sync), and `AppHeader` Provenance modal. Pre-sync `AqiTrendChart` 24h empty state correctly populated (`3` canvases rendered) once live CPCB data synced. |
| 2 | **Air Quality Map** | **PASS** | Maps `28` feed markers (`16` distinct physical sites; `12` OpenAQ co-located mirrors disclosed). Filters (`All Sources`, `CPCB (Sub-Index)`, `OpenAQ (Physical)`, `AirGradient Community`), pollutant chips, sort order, stale/outdated badges (`OUTDATED PM2.5`, `STALE (13.24h)`), `CO UNIT CHECK`, and `StationDetailModal` work cleanly. |
| 3 | **Ward Intelligence** | **PARTIAL** | Nearest-station geodesic coverage (`12` CPCB stations, mean spacing `3.44 km`), `3 km` buffers, and underserved corridors render cleanly with explicit disclaimers (`BBMP Ward Polygons: Not Loaded (0)`, `KRIGING: NOT IMPLEMENTED`). Actual ward polygons and Kriging predictions remain unimplemented (`0` DB rows), as disclosed. |
| 4 | **Forecasts** | **PASS** | `24h`, `48h`, `72h`, and `120h` views work with `Modelled AQI`, `PM2.5 (µg/m³)`, `PM10 (µg/m³)`, `NO2 (µg/m³)`, IST timestamps, rolling CPCB-window modelled NAQI, and `MODELLED ESTIMATE (NO ML CORRECTION)` attribution. Trailing hours past `2026-12-10T12:00Z` on `120h` show `--` / `Unavailable` honestly where CAMS AQ stops. |
| 5 | **Why Is The Air Bad?** | **PASS** *(after fix)* | Displays derived Ventilation Coefficient (`3,027.8 m²/s`), PM2.5/PM10 ratio (`0.47` inverted from CPCB sub-indices), Open-Meteo `weather_context` (BLH `1090 m`, `27.0°C`, wind `10.0 km/h`), and rule-based factors with zero unsupported ML claims. Added prominent `Data Freshness Notice:` banner for stale-CPCB / live-weather cross-comparisons. |
| 6 | **Health Advisories** | **PASS** | Dynamically reflects CPCB NAQI category (`Satisfactory`), pollutant advisories on `aqi_subindex`, risk levels, diurnal activity windows, and displays `stale_warning` banner whenever ground telemetry exceeds freshness threshold. |
| 7 | **Clean Routes** | **PASS** *(after fix)* | Compares `Direct` vs `Alternate` corridors across hub pairs using `4.5 km` CPCB station corridor proximity and `ESTIMATED CORRIDOR COMPARISON` / routing limitation disclaimers. Fixed OpenAQ marker leakage on map so only `12` CPCB stations render (`14` Leaflet paths = `2` polylines + `12` markers). |
| 8 | **Citizen Reports** | **PASS** | Enforces description validation (`>= 5` chars), submits `POST /api/v1/reports` to PostGIS `pollution_reports` (`status='pending'`), persists across full page reload, supports category filters/map pins, and clearly labels reports as `unverified` (`photo_upload_supported: false`). Verified test row (`id=3`) cleaned after QA. |

---

## 4. Backend API Audit

All `16` registered FastAPI endpoints were tested live (`http://127.0.0.1:8000`) and verified for HTTP codes, schemas, numeric validity, units, IST/UTC ISO formatting, source isolation, and error handling:

- **Core Health & Root:** `GET /` (`200`, `22.3ms`), `GET /health` (`200`, `14.5ms`).
- **Telemetry & Stations:**
  - `GET /api/v1/overview/summary` (`200`, `1143.2ms`): Strict `cpcb_datagov` filter verified; returns `measurement_semantics="cpcb_subindex"` and excludes OpenAQ.
  - `GET /api/v1/stations` (`200`, `1932.6ms`), `?source=cpcb_datagov` (`200`, `1721.6ms`), `?source=openaq` (`200`, `1354.3ms`), `GET /api/v1/stations/{station_id}` (`200`, `489–620ms`): Isolate semantics per station (`cpcb_subindex` vs `openaq_concentration`), attach per-sensor freshness & `unit_warning`, and expose mirror overlap metadata (`12` overlapping, `16` distinct physical sites).
  - `GET /api/v1/stations/timeseries` (`200`, `267.6ms`): Defaults citywide queries to `cpcb_datagov` and rejects mixed semantics (`MixedSemanticsError`).
- **Forecasts, Weather, Intelligence, Spatial, Reports, Ingestion:**
  - `GET /api/v1/forecasts/hourly?hours=24|48|72|120&refresh=false` (`200`, `1673–1706ms`)
  - `GET /api/v1/weather/current?refresh=false` (`200`, `1594.9ms`)
  - `GET /api/v1/intelligence/analysis` (`200`, `1537.8ms`)
  - `GET /api/v1/health/advisories` (`200`, `746.1ms`)
  - `GET /api/v1/wards/coverage` (`200`, `1826.5ms`)
  - `GET /api/v1/routes/compare?origin=Silk%20Board&destination=Whitefield` (`200`, `1784.5ms`)
  - `GET /api/v1/reports` (`200`, `380.4ms`), `POST /api/v1/reports` (verified `201`/persisted via UI)
  - `GET /api/v1/ingestion/status` (`200`, `748.0ms`), `POST /api/v1/ingestion/trigger` (`200`), `POST /api/v1/ingestion/openaq/trigger` (`200`)
- **Negative & Validation Cases:**
  - `GET /api/v1/stations/nonexistent_xyz` -> HTTP `404`
  - `GET /api/v1/forecasts/hourly?hours=999` -> HTTP `422` (`<= 120`)
  - `GET /api/v1/stations/timeseries?start_time=2026-12-06T12:00:00Z&end_time=2026-12-01T00:00:00Z` -> HTTP `400`

---

## 5. Database Audit (Supabase PostgreSQL / PostGIS)

- **Alembic State:** Current revision `e7f2c9a1d412 (head)` matches repository migration heads cleanly.
- **Integrity Checks:** `0` duplicate `(station_id, pollutant_id, observation_timestamp)` rows in `station_measurements`; `0` negative or `NULL` measurement values in `station_measurements`.
- **All `16` Database Tables Audited:**

| Table | Row Count | Purpose / Status |
| --- | --- | --- |
| `monitoring_stations` | `28` | `12` `cpcb_datagov` + `16` `openaq` (`14` CPCB/KSPCB mirrors [`12` overlapping], `2` AirGradient) |
| `pollutants` | `7` | `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, `NH3` |
| `station_measurements` | `2,048` *(2,003 pre-sync + 45 live CPCB inserted)* | Pre-computed CPCB sub-indices (`cpcb_subindex`) + isolated OpenAQ native concentrations (`openaq_concentration`) |
| `cams_forecast_data` | `3,900` | Open-Meteo / CAMS hourly modelled concentrations (`reference_time` max `2026-12-06T06:00:00Z`) |
| `weather_observations` | `6` | Open-Meteo surface meteorology snapshots (max `2026-12-06T06:30:00Z`) |
| `ingestion_runs` | `96` *(95 pre-sync + run #98)* | Full CPCB (`CPCB/data.gov.in`) & OpenAQ (`openaq`) run history |
| `spatial_ref_sys` | `8,500` | PostGIS EPSG/CRS definitions |
| `alembic_version` | `1` | `e7f2c9a1d412` |
| `pollution_reports` | `0` *(after QA test row `id=3` cleanup)* | Reserved & active for Citizen Reports |
| `aqi_observations`, `wards`, `spatial_grid`, `kriging_predictions`, `forecast_corrections`, `satellite_no2_observations`, `fire_hotspots` | `0` each | Intentionally reserved/unimplemented tables; UI honestly reflects unpopulated state without fake rows |

---

## 6. External Source Connectivity Summary

1. **CPCB / `api.data.gov.in` (Resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`):**
   - Requests without `User-Agent` hit `ReadTimeout` (`45.4s`). `CPCBDataGovFetcher().fetch()` (with `User-Agent: SAANS-Platform/1.0` and `filters[state]=Karnataka`, `filters[city]=Bengaluru`) responds with HTTP `200` in `723ms`, returning `56` records across `8` stations (`06-12-2026 11:00:00` IST = `2026-12-06T05:30:00Z`).
   - Semantics (`cpcb_subindex`) strictly preserved.
2. **Open-Meteo Weather & Air Quality APIs:**
   - Weather API HTTP `200` (`current`: `2026-12-06T06:30Z`, `27.0°C`, `35%`, `10.0 km/h`, `41°`).
   - Air Quality CAMS API HTTP `200` (`144` hourly slots `2026-12-05T00:00 .. 2026-12-10T23:00`; pollutant values extend through `2026-12-10T12:00Z`). Distinctly classified as `modelled_concentration` / `modelled_meteorology`.
3. **OpenAQ API v3:**
   - HTTP `200` with `OPENAQ_API_KEY`; `16` active Bengaluru locations (`82` supported records, `88` unsupported metrics excluded, `0` duplicates on repeat run). CO `ppb` anomaly (`0.16–2.39 ppb`) and `Bellandur` sensor lag (`8,664.60h`) verified and explicitly flagged.

---

## 7. Data Freshness Summary

See full source/station/pollutant table in [SAANS_DATA_FRESHNESS_REPORT.md](file:///c:/Users/ayank/Coding/projects/Saans/SAANS_DATA_FRESHNESS_REPORT.md).

- **CPCB / data.gov.in:** Pre-sync DB was `Outdated` (`110.15h`, `2026-12-01T16:30:00Z`). Post manual `Sync Now`, the `8` active stations advanced to **`Fresh` (`1.24h`, `2026-12-06T05:30:00Z`)**, while `4` missing stations (`Peenya`, `Sanegurava Halli`, `Hombegowda Nagar`, `Kasturi Nagar`) remain `Outdated` (`110–1,236h`) along with `NA` sensors at `Bapuji Nagar` (`PM2.5/PM10`), `Hebbal` (`NH3/NO2`), and `Shivapura_Peenya` (`SO2`).
- **Open-Meteo:** Weather current observation `2026-12-06T06:30:00Z` (**`Fresh`**, `< 0.2h`); CAMS forecast run reference `2026-12-06T06:00:00Z`, valid through `2026-12-10T12:00:00Z`.
- **OpenAQ v3:** Per-sensor audit ranges from **`Fresh`** (`Koramangala` PM2.5 `1.60h`), **`Delayed`** (`13.1–16.6h` for most active CPCB mirrors), **`Stale`** (`24.3–70.1h` for `Sanegurava Halli`, `Peenya`, `Hebbal` NO2, `Jigani` 5 params, `Shivapura_Peenya` SO2), to **`Outdated`** (`96.35h–8,664.60h` for `Peenya` PM10, `Hombegowda Nagar`, `Kasturi Nagar`, `Jigani` SO2, `Kadabesanahalli`, `Bellandur` PM2.5).

---

## 8. Scheduler Verification

- **Runtime Finding:** The periodic ingestion scheduler is **NOT running** in the local backend process (`ENABLE_EMBEDDED_SCHEDULER=False` by default in `backend/app/core/config.py` and omitted from root `.env`; `task-1876.log` shows no scheduler startup). Consequently, CPCB ingestion had stalled between `2026-12-01T17:20:41Z` (Run `#91`) and manual `Sync Now` during this audit (`2026-12-06T06:43:23Z`, Run `#98`).
- **Misleading Status Field Observed:** `GET /api/v1/ingestion/status` reports `scheduler.enabled = true` (from `CPCB_SCHEDULER_ENABLED`) even when `ENABLE_EMBEDDED_SCHEDULER=False` and `scheduler.is_running=False`.
- **Pipeline Resilience Verified:** On-demand ingestion (`POST /api/v1/ingestion/trigger` and `/openaq/trigger`), advisory locks, bounded retries, duplicate prevention (`0` inserted on immediate OpenAQ re-run), and OpenAQ isolation from CPCB/Open-Meteo all work cleanly.

---

## 9. Frontend & Browser QA

- **Automated Lint & Build:** `npx oxlint .` -> **`0 errors`** (`10` pre-existing `react(set-state-in-effect)` warnings); `tsc -b && vite build` -> succeeded in `431ms`.
- **Headless Chrome Playwright QA (Desktop `1440×900` & Mobile `390×844`):**
  - Visited and interacted with all `8` routes: **`0` console errors**, **`0` JavaScript page errors**, **`0` broken images/tiles**, **`0` backend API failures**, and **`0px` horizontal layout overflow** across all `16` viewport-page combinations.
  - Verified desktop charts (`3` Chart.js canvases rendering after sync: `520×270`, `520×277`, `1095×260`), Leaflet maps, filters, modals, Clean Routes hub comparison, and Citizen Report validation + PostGIS persistence across reload.

---

## 10. Production Deployment Verification

- **Configured Blueprints:** [render.yaml](file:///c:/Users/ayank/Coding/projects/Saans/render.yaml) defines `saans-backend` (`ENABLE_EMBEDDED_SCHEDULER=true`, `CPCB_SCHEDULER_ENABLED=true`, `CORS_ORIGINS="*"`, missing `OPENAQ_API_KEY`); [vercel.json](file:///c:/Users/ayank/Coding/projects/Saans/frontend/vercel.json) sets SPA rewrites.
- **Live Cloud Probe Findings:**
  - `https://saans-api.onrender.com/health`, `/`, `/api/v1/stations`, and `/api/v1/overview/summary` all returned **`404 Not Found`** (`cloudflare`). Inspecting `https://saans-api.onrender.com/openapi.json` revealed it runs an **incompatible legacy/different API schema** (`/api/health` Phase 8, `/api/air/current`, etc.).
  - `https://saans.vercel.app` resolves to an unrelated Carnegie Mellon group (`SAANS A Cappella`). No deployed frontend URL for this repository exists in `.env` or repo config.
  - `git remote` (`origin`: `ayank04/Saans.git`) last commit is `a0af1a5`; current CPCB sub-index corrections, Alembic migrations (`d4e9a1c2b305`, `e7f2c9a1d412`), Open-Meteo service, OpenAQ integration, and UI fixes remain **local uncommitted changes**.
  - **Conclusion:** Local full-stack (`127.0.0.1:5173` -> `127.0.0.1:8000` -> Supabase) is verified; cloud Render/Vercel production deployment is **not synced or active**.

---

## 11. Bugs Found

1. **[Fixed] OpenAQ Mirror Markers Overlaid on Clean Routes Map (`CleanRoutesPage.tsx`):** `CleanRoutesPage` plotted all `28` feeds from `fetchLiveStations()` onto the Leaflet corridor map, stacking OpenAQ `"AQI: N/A (Unavailable)"` dots over primary CPCB markers even though corridor calculations only use CPCB stations.
2. **[Fixed] Missing Stale-Data Cross-Comparison Notice (`WhyIsTheAirBadPage.tsx`):** When measured CPCB baselines lagged behind live Open-Meteo meteorology (`analysis.is_stale === true`), no prominent banner alerted the user (unlike `HealthAlertsPage`).
3. **[Open / Operational] Embedded Scheduler Disabled Locally & Status Flag Ambiguity:** `ENABLE_EMBEDDED_SCHEDULER=False` by default leaves local backend without automatic polling unless set in `.env`, while `/api/v1/ingestion/status` still sets `scheduler.enabled = true`.
4. **[Open / Deployment] Remote Render URL & Config Drift:** `frontend/.env.example` points to `saans-api.onrender.com` (`404` on SAANS routes); `render.yaml` omits `OPENAQ_API_KEY`; latest local code is uncommitted.
5. **[Open / Minor UI] Literal JSX Backticks (`CitizenReportsPage.tsx`):** Lines 195 and 426 render literal markdown backticks in plain JSX strings (`` `pollution_reports` ``, `` `status = pending` ``). Left untouched outside core defect scope.

---

## 12. Fixes Applied (Verified Safe & Re-Tested)

- [CleanRoutesPage.tsx](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/CleanRoutesPage.tsx): Filtered corridor map overlay markers strictly to primary CPCB stations (`stations.filter((st) => st.source !== 'OpenAQ')`). Verified `14` Leaflet paths (`2` corridor polylines + `12` CPCB markers) in Playwright.
- [WhyIsTheAirBadPage.tsx](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/WhyIsTheAirBadPage.tsx): Added prominent amber `Data Freshness Notice:` banner whenever `analysis?.is_stale` is true. Verified rendering in Playwright prior to sync.
- **Post-Fix Regression Runs:** `pytest tests/ -v` -> **`226 passed, 0 failed`** (`1.74s`); `npx oxlint .` -> **`0` errors**; `npm run build` (`vite build`) -> succeeded in `431ms`; Playwright QA + live `Sync Now` passed with `0` console/page errors.

---

## 13. Remaining Limitations

1. Unpopulated reserved tables (`wards`, `spatial_grid`, `kriging_predictions`, `forecast_corrections`, `satellite_no2_observations`, `fire_hotspots`, `aqi_observations`) keep Ward Polygons (`0`), Kriging (`NOT IMPLEMENTED`), and XGBoost ML forecast bias correction inactive (all honestly disclosed in UI/API).
2. `4` of `12` CPCB monitoring stations are currently absent from upstream `data.gov.in` live responses (`Hombegowda Nagar`, `Kasturi Nagar`, `Peenya`, `Sanegurava Halli`), and several active stations omit PM/gas sensors (`NA`).
3. OpenAQ CPCB CO sensors report `< 3 ppb` (`parameter.id=102` upstream mismatch), `Bellandur` PM2.5 sensor is ~1 year outdated, and `Koramangala` owner indicates `"Indoor"`.
4. Citizen report photo upload storage is not implemented (`photo_upload_supported: false`).
5. Cloud Render/Vercel production deployment requires committing/pushing changes, updating `render.yaml` (`OPENAQ_API_KEY`), and updating `frontend/.env.example` / `VITE_API_BASE_URL` to the actual deployed SAANS backend.

---

## 14. Final Demonstration Readiness Verdict

**Verdict: `DEMO READY WITH DISCLOSED LIMITATIONS`**

SAANS is ready for a live demonstration on the verified local stack (`127.0.0.1:5173` + `127.0.0.1:8000` + Supabase) with the above source, scheduler, unimplemented-feature, and cloud-deployment limitations clearly disclosed.
