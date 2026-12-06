# SAANS — Final Stabilization Report

**Project:** SAANS (Hyperlocal Air Intelligence Platform for Bengaluru)  
**Audit & Stabilization Date:** 2026-12-06  
**Final Verdict:** **DEMO READY WITH DISCLOSED LIMITATIONS**

---

## 1. Executive Summary

SAANS has been stabilized end-to-end across its FastAPI backend, PostgreSQL/PostGIS persistence layer, automated background ingestion scheduler, deployment manifests, and React/TypeScript frontend. All scientifically validated CPCB NAQI calculations (`cpcb_subindex` from `data.gov.in` resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`), OpenAQ v3 unit/source isolation, Open-Meteo meteorological dispersion, and PostgreSQL integrity guarantees remain intact.

Features that lack complete spatial inputs, ML calibration, or valid up-to-date observations are now cleanly hidden, gated, or accurately relabeled rather than presenting placeholder zeros, stale claims, or misleading indicators.

---

## 2. Issues Resolved

### A. Deployment Configuration & Production Drift
1. **`render.yaml` hardened for production:**
   - Updated `startCommand` to `"alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT"` so schema migrations execute automatically before FastAPI binds.
   - Added `OPENAQ_API_KEY` (`sync: false`) and `OPENAQ_ENABLED: "true"`.
   - Aligned `DATA_STALENESS_HOURS: "3.0"` and `ENABLE_EMBEDDED_SCHEDULER: "true"`.
2. **`frontend/.env.example` corrected:**
   - Replaced the legacy stale reference (`https://saans-api.onrender.com/api/v1`, which was confirmed to serve an incompatible older Phase 8 FastAPI app returning `404` on `/health` and `/api/v1/*`) with local/redeploy instructions warning against pointing to an un-redeployed legacy service.

### B. Background Ingestion Scheduler Activation & Honest Runtime Status
1. **Resolved config split-brain (`backend/app/core/config.py`, `backend/app/main.py`, `backend/app/scheduler.py`):**
   - Previously, `CPCB_SCHEDULER_ENABLED` was `True` while `ENABLE_EMBEDDED_SCHEDULER` defaulted to `False`, causing `/api/v1/ingestion/status` to report `"enabled": true` even when no background scheduler loop was running.
   - Unified configuration (`ENABLE_EMBEDDED_SCHEDULER: bool = True`, guarded by PostgreSQL advisory locks `CPCB_ADVISORY_LOCK_ID=84729103` and `OPENAQ_ADVISORY_LOCK_ID=84729104`) and added explicit cycle outcome logging (`fetched`, `inserted`, `skipped`, OpenAQ and Open-Meteo status).
2. **Runtime truth exposed (`backend/app/schemas/ingestion.py`, `backend/app/services/ingestion_service.py`):**
   - `SchedulerStatus` now exposes both `enabled` (`CPCB_SCHEDULER_ENABLED && ENABLE_EMBEDDED_SCHEDULER`), live `is_running` inspected from `app.scheduler.scheduler`, and a human-readable `status_note`.
   - Verified live on `http://127.0.0.1:8000/api/v1/ingestion/status`: `"enabled": true, "is_running": true`, executed live startup cycle inserting `47` records (`0` duplicates).

### C. Unified Global 4-Tier Data Freshness Indicator
1. **Backend standardization (`evaluate_data_freshness` in `backend/app/services/ingestion_service.py`):**
   - Unified `stations.py`, `overview.py`, and `ingestion_service.py` on a single 4-tier threshold helper (`DATA_STALENESS_HOURS = 3.0`):
     - **Fresh:** `0–3h` (`is_stale: false`)
     - **Delayed:** `>3–24h` (`is_stale: true`)
     - **Stale:** `>24–72h` (`is_stale: true`)
     - **Outdated:** `>72h` (`is_stale: true`)
     - **Unavailable:** missing observation timestamp
2. **Frontend standardization (`frontend/src/utils/freshness.ts`, `frontend/src/components/common/FreshnessBadge.tsx`):**
   - Deployed a unified `<FreshnessBadge />` indicator across the global header (`AppHeader.tsx`), `OverviewPage.tsx`, `MapExplorerPage.tsx`, `StationDetailModal.tsx`, `ForecastsPage.tsx`, `WhyIsTheAirBadPage.tsx`, `HealthAlertsPage.tsx`, `CleanRoutesPage.tsx`, and `WardIntelligencePage.tsx` with explicit IST timestamps (`Asia/Kolkata`) and `(SAANS display thresholds)` attribution.

### D. CPCB Station Coverage & OpenAQ Visibility Rules
1. **Confirmed root cause of non-reporting CPCB stations:**
   - Queried live `https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` across all of Karnataka (`182` records).
   - `Peenya, Bengaluru - CPCB` recovered in the live feed (`06-12-2026 12:00:00` IST), leaving **`9/12` Bengaluru CPCB stations fresh (`0.8h` old)**.
   - The remaining `3` stations (`Hombegowda Nagar`, `Kasturi Nagar`, `Sanegurava Halli`) returned `0` records across the entire upstream Karnataka feed, confirming genuine upstream non-publication rather than a SAANS filter or normalization defect.
2. **OpenAQ & Outdated Visibility Enforcement (`MonitoringMap.tsx`, `StationDetailModal.tsx`, `MapExplorerPage.tsx`, `openaq.py`):**
   - **Suspicious CO (`< 20 ppb`, e.g., `1.14 ppb`) and unknown-unit readings:** Preserved untouched in PostgreSQL; numeric values are hidden from normal UI pollutant cards, map markers, and popups and replaced with an explanatory unit-check warning.
   - **Outdated (`>72h`) sensors and stations:** Excluded from current numeric claims (`Outdated (>72h)` / hidden from live AQI displays).
   - **Missing pollutants:** Explicitly labeled `No recent reading`.
   - **Co-located mirrors vs community monitors:** Clearly labeled (`CPCB MIRROR`, `CPCB VIA OPENAQ`, `COMMUNITY MONITOR`) and strictly isolated from CPCB NAQI calculations.

### E. Incomplete Feature Hiding, Clean Labeling & Forecast Hygiene
1. **Ward Intelligence → Monitoring Coverage:** Renamed navigation item (`AppSidebar.tsx`), page header (`AppHeader.tsx`), and `WardIntelligencePage.tsx` to **Monitoring Coverage**, removing incomplete ward-polygon/Kriging warning badges (`BBMP Ward Polygons: Not Loaded`, `KRIGING: NOT IMPLEMENTED`) while retaining honest 3 km station buffers and geodesic spatial gaps.
2. **Forecasts (`open_meteo_service.py`, `ForecastsPage.tsx`):** Stripped trailing null CAMS hours (`null_points=0` across `110` valid hours in the `120h` query) and avoided overlaying outdated ground AQI onto model charts.
3. **Health Advisories (`HealthAlertsPage.tsx`):** Gated risk badges, activity windows, pollutant warnings, and group advisories so all current health risk claims are hidden if CPCB telemetry is `outdated` (`>72h`), `unavailable`, or lacks a valid AQI.
4. **Why Is the Air Bad? (`WhyIsTheAirBadPage.tsx`):** Hid outdated/unavailable derived particulate ratio and dominant pollutant cards while keeping Open-Meteo ventilation and meteorological cards intact.
5. **Clean Routes (`CleanRoutesPage.tsx`, `spatial.py`):** Relabeled clearly as **Indicative Corridor Comparison**, excluded `outdated` (`>72h`) stations in backend corridor averages, and hid corridor cards/comparisons whenever citywide telemetry is `outdated`/`unavailable` or a corridor lacks nearby active stations.
6. **Citizen Reports (`CitizenReportsPage.tsx`):** Fixed literal markdown backtick characters in subtitle text and retained explicit unverified/no-moderation/no-photo-upload disclosures.

---

## 3. Verification Executed After Final Edits

| Check | Result |
| :--- | :--- |
| Backend unit & integration tests (`pytest tests/ -v`) | **226 passed, 0 failed** (`1.90s`) |
| Frontend linter (`npx oxlint .`) | **0 errors** (`10` pre-existing React hook effect warnings on mount loaders, `25` files checked) |
| Frontend TypeScript + Vite build (`npm run build`) | **Passed** (`1,933` modules, `447ms`) |
| PostgreSQL / Alembic integrity check | `alembic_version = e7f2c9a1d412`, `2,095` rows in `station_measurements`, `0` duplicates, `0` negative, `0` null |
| Live backend + scheduler (`127.0.0.1:8000`) | `GET /health` ok; scheduler `enabled: true, is_running: true`; latest CPCB obs `2026-12-06T06:30:00Z` (`0.8h` old); `92 (Satisfactory)` |
| Playwright Desktop QA (`1440×900`, all 8 routes + modal) | **0 console errors, 0 uncaught JS errors, 0 failed API requests (`>=400`), `0px` horizontal overflow** |
| Playwright Mobile QA (`390×844`, all 8 routes) | **0 console errors, 0 uncaught JS errors, 0 failed API requests (`>=400`), `0px` horizontal overflow** |

---

## 4. Known Limitations (Honest Scope)

1. Official 198-ward BBMP polygons and Kriging spatial interpolation are not implemented (`Monitoring Coverage` uses geodesic 3 km station buffers).
2. Forecast values come directly from ECMWF/CAMS via Open-Meteo without local XGBoost bias correction.
3. Three CPCB stations (`Hombegowda Nagar`, `Kasturi Nagar`, `Sanegurava Halli`) remain absent upstream in `data.gov.in` and are suppressed from live numeric claims as `Outdated (>72h)`.
4. OpenAQ CO `ppb` values below `20 ppb` retain possible upstream `mg/m³`/`ppm` mislabeling; numeric display is hidden pending upstream resolution.
5. Public cloud redeployment to Render & Vercel requires applying the updated repository manifests (`render.yaml` and Vercel `VITE_API_BASE_URL`) as documented in `SAANS_DEPLOYMENT_GUIDE.md`.
