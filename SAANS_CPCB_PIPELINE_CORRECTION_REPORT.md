# SAANS — CPCB Data Model & AQI Pipeline Correction Report

**Date:** 2026-12-02  
**Scope:** End-to-end remediation across PostgreSQL schema, Alembic migration, CPCB normalizer & ingestion pipeline, AQI calculation engine, Open-Meteo rolling forecast service, FastAPI endpoints/schemas, React/TypeScript frontend (all 8 views), and regression tests.  
**Upstream Resource Corrected:** `data.gov.in` CPCB Real-Time Air Quality resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` (pre-computed `0–500` pollutant AQI sub-indices, dimensionless).

---

## 1. Executive Summary of the Architectural Fix

Previously, SAANS ingested dimensionless `0–500` integer AQI sub-indices from CPCB `data.gov.in` resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` as physical concentrations (`μg/m³` and `mg/m³`), relied on an ad-hoc `CO <= 10.0` conversion heuristic, and re-ran CPCB concentration breakpoint interpolation on values that were already AQI sub-indices (**double-indexing**).

### Verified Before vs. After (Bengaluru Live Snapshot — `2026-12-01T16:30:00Z`)

| Metric | Before (Double-Indexed) | After (Corrected Sub-Index Path) |
|---|---|---|
| **Citywide NAQI** | `133` (**Moderate**) | **`90`** (**Satisfactory**) |
| **Citywide Dominant Pollutant** | `PM2.5` (double-indexed from `69.67`) | **`PM10`** (mean sub-index `89.86 -> 90`) |
| **Citywide `PM2.5` Label** | `69.67 µg/m³` | **`69.67 aqi_subindex`** (`Sub-Index 70`) |
| **Citywide `CO` Label** | Converted via heuristic to `0.82 mg/m³` | **`41.12 aqi_subindex`** (`Sub-Index 41`) |
| **Silk Board Station AQI** | `217` (**Poor**) | **`95`** (**Satisfactory**, dominant `PM2.5`) |
| **PM2.5 / PM10 Ratio (`Why Is The Air Bad?`)** | Direct sub-index division (`69.67 / 89.86 = 0.78`) | **`0.47`** (`derived_concentration` via breakpoint inversion) |
| **Health Advisories Pollutant Check** | Divided sub-indices by NAAQS `µg/m³`/`mg/m³` limits | Direct CPCB AQI tier check (`Good`..`Severe`); `standard_limit=null`, `ratio_pct=null` |

---

## 2. Database Preservation & Migration

* **Schema Changes ([`backend/app/models/schema.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/models/schema.py)):**
  * `StationMeasurement`: added `measurement_semantics` (`String`, non-null) and `source_resource_id` (`String`, nullable).
  * `CAMSForecastData`: added `measurement_semantics` (`String`, server default `modelled_concentration`).
  * `WeatherObservation`: added `measurement_semantics` (`String`, server default `modelled_meteorology`).
  * `PollutionReport`: added `measurement_semantics` (`String`, server default `user_submitted`).
* **Non-Destructive Migration ([`backend/alembic/versions/d4e9a1c2b305_add_measurement_semantics_provenance.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/alembic/versions/d4e9a1c2b305_add_measurement_semantics_provenance.py)):**
  * Applied cleanly (`alembic upgrade head` -> `d4e9a1c2b305 (head)`).
  * Strictly preserved all numeric `value` and `observation_timestamp` fields.
  * Reclassified rows **only** where `source = 'cpcb_datagov'` (`1,921` rows) to `measurement_semantics = 'cpcb_subindex'`, `unit = 'aqi_subindex'`, and `source_resource_id = '3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69'`. Any non-CPCB rows without explicit provenance default safely to `'unverified'`.
* **Post-Migration Verified Supabase Counts:**
  * `station_measurements`: `1,921` rows (`cpcb_subindex`, `aqi_subindex`, `cpcb_datagov`, `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`).
  * `cams_forecast_data`: `1,440` rows (`modelled_concentration`, `μg/m³`).
  * `weather_observations`: `3` rows (`modelled_meteorology`).

---

## 3. Ingestion & AQI Calculation Architecture

### CPCB Ingestion & Normalizer
* Updated [`backend/app/ingestion/normalizers/cpcb_datagov.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/ingestion/normalizers/cpcb_datagov.py), [`backend/app/services/ingestion_service.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/services/ingestion_service.py), and [`backend/app/ingestion/pipeline.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/ingestion/pipeline.py).
* Removed the `mg/m³`/`μg/m³` unit inference fallback for resource `3b01bcb8`. Values missing `pollutant_unit` are stored with `unit = "aqi_subindex"`, `measurement_semantics = "cpcb_subindex"`, and `source_resource_id = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"`.
* Bounded live CPCB `data.gov.in` check: fetched `63` raw records and normalized `52` valid readings cleanly (`11` excluded for upstream `NA`), e.g. `RVCE-Mailasandra` `CO = 102.0` (`unit='aqi_subindex'`, `measurement_semantics='cpcb_subindex'`).

### Separated AQI Calculation Paths ([`backend/app/services/aqi_engine.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/services/aqi_engine.py))
1. **`calculate_aqi_from_sub_indices(...)`**: Direct CPCB aggregation for `cpcb_subindex` streams. Never calls concentration breakpoints; rounds sub-indices (`0–500`, caps `>500` with explicit audit note); requires `>= 3` pollutants including `PM2.5` or `PM10`; sets `overall_aqi = max(sub_indices)`. Returns `dominant_pollutant = None` when criteria are not met.
2. **`calculate_aqi_from_concentrations(...)`**: Physical-concentration NAQI path aligned to official IIT Kanpur / CPCB CUPS/2014-15 continuous segments (`I_lo in {0, 50, 100, 200, 300, 400}`, Severe ceilings `[380, 510, 520, 2400, 51, 1288, 2400]` capped at `500`). Enforces CPCB rolling windows when evaluating hourly feeds (`>= 16/24h` for `PM2.5, PM10, NO2, SO2, NH3`; `>= 6/8h` for `CO, O3`).
3. **`validate_homogeneous_semantics(...)` / `MixedSemanticsError`**: Refuses combining sub-index records with concentration records (`mixed_rejected`). Removed legacy `normalize_co_reading` (`CO <= 10.0`) heuristic from all production code.

### Open-Meteo Forecasts ([`backend/app/services/open_meteo_service.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/services/open_meteo_service.py))
* Fetches `past_days=1` + `forecast_days=5` so true trailing `24h` (`>=16h`) and `8h` (`>=6h`) rolling means are computed for Open-Meteo/CAMS physical concentrations (`modelled_concentration`).
* When insufficient trailing hours exist (e.g., short DB fallback or 1-hour snapshots), `modelled_aqi`, `aqi_category`, and `dominant_pollutant` are set to `None` with `aqi_basis = "insufficient_rolling_window"` rather than computing CPCB AQI from 1-hour snapshots.

---

## 4. API & Frontend Updates

### Backend APIs & Schemas
* [`overview.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/api/v1/overview.py) & [`schemas/overview.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/schemas/overview.py): Exposes `measurement_semantics`, `source_resource_id`, `pollutant_units`, `data_classification="measured_subindex"`, mixed-semantics refusal, and routes `cpcb_subindex` directly to `calculate_aqi_from_sub_indices`.
* [`stations.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/api/v1/stations.py), [`schemas/station.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/schemas/station.py), & [`schemas/timeseries.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/schemas/timeseries.py): Removed CO heuristic across `/stations`, `/stations/{id}`, and `/stations/timeseries`; added `measurement_semantics` and `source_resource_id`; added mixed-semantics rejection in timeseries and station builders.
* [`intelligence.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/api/v1/intelligence.py): Health advisories now evaluate CPCB sub-indices by AQI tier (`standard_limit=None`, `ratio_pct=None`, `exceeds_standard=None`); Environmental Analysis derives `pm25_pm10_ratio` (`0.47`) explicitly via `sub_index_to_concentration` tagged `pm25_pm10_ratio_semantics = "derived_concentration"`.
* [`spatial.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/api/v1/spatial.py), [`forecasts.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/api/v1/forecasts.py), & [`reports.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/app/api/v1/reports.py): Added explicit `pm_unit = "aqi_subindex"` and `measurement_semantics` across ward coverage, clean routes, forecasts/weather, and citizen reports.

### Frontend Components & All 8 Pages
* [`services/api.ts`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/services/api.ts) & [`types/dashboard.ts`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/types/dashboard.ts): Removed client-side `calculatePm25SubIndex` / `calculatePm10SubIndex` re-indexing in `transformApiStation`; formatted `aqi_subindex` as `Sub-Index`.
* [`OverviewPage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/OverviewPage.tsx), [`PollutantComparisonChart.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/components/dashboard/PollutantComparisonChart.tsx), [`AqiTrendChart.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/components/dashboard/AqiTrendChart.tsx): Replaced NAAQS concentration limits/exceedance % bars and `µg/m³` labels with CPCB `0–500` Sub-Index cards, tier-colored bar chart (`0–50 Good`, `51–100 Satisfactory`, `101–200 Moderate`, `>200 Poor+`), and Sub-Index hourly trend labels.
* [`MapExplorerPage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/MapExplorerPage.tsx), [`MonitoringMap.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/components/dashboard/MonitoringMap.tsx), [`StationDetailModal.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/components/dashboard/StationDetailModal.tsx): Removed `µg/m³` and `% of 24h limit` bars; displays `CPCB Pollutant Sub-Indices (0–500 AQI Scale)` and `Sub-Index` badges.
* [`WardIntelligencePage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/WardIntelligencePage.tsx), [`CleanRoutesPage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/CleanRoutesPage.tsx), [`WhyIsTheAirBadPage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/WhyIsTheAirBadPage.tsx), [`HealthAlertsPage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/HealthAlertsPage.tsx): Labeled CPCB metrics as `Sub-Index` / `Sub-Idx`, clarified derived `PM2.5 / PM10` ratio provenance, and updated Health Alerts from NAAQS concentration limits to AQI tier cards.
* [`ForecastsPage.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/pages/ForecastsPage.tsx) & [`ForecastChart.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/components/dashboard/ForecastChart.tsx): Kept Open-Meteo `µg/m³` concentrations isolated from CPCB sub-indices (no CPCB sub-index baseline plotted on `µg/m³` metrics; AQI Index baseline plotted only on the rolling `Modelled NAQI` index view).
* [`AppHeader.tsx`](file:///c:/Users/ayank/Coding/projects/Saans/frontend/src/components/layout/AppHeader.tsx): Updated the **Data Provenance & Scientific Audit** modal to explain `cpcb_subindex` (`3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`) vs `modelled_concentration` (`Open-Meteo/CAMS`) vs `derived_concentration`.

---

## 5. Verification Results

| Check | Result | Scope & Notes |
|---|---|---|
| **Alembic Migration (`alembic upgrade head`)** | **PASSED** (`d4e9a1c2b305 (head)`) | Zero deleted rows; `1,921` CPCB rows tagged `cpcb_subindex` / `aqi_subindex`. |
| **Backend Test Suite (`pytest tests/ -v`)** | **217 passed, 0 failed** (`1.78s`) | Includes updated [`test_aqi_engine.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/services/test_aqi_engine.py), [`test_independent_cpcb_reference.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/services/test_independent_cpcb_reference.py), [`test_schema_and_semantics_regression.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/services/test_schema_and_semantics_regression.py), [`test_overview.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/api/test_overview.py), [`test_stations.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/api/test_stations.py), [`test_timeseries.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/api/test_timeseries.py), [`test_forecasts_and_weather.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/api/test_forecasts_and_weather.py), [`test_intelligence_and_spatial.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/api/test_intelligence_and_spatial.py), [`test_cpcb.py`](file:///c:/Users/ayank/Coding/projects/Saans/backend/tests/ingestion/test_cpcb.py). |
| **Frontend Lint (`npm run lint`)** | **PASSED** (`0` errors, `10` pre-existing hook warnings) | Audited all 23 frontend TypeScript/TSX files via `oxlint`. |
| **Frontend Build (`npm run build`)** | **PASSED** (`tsc -b && vite build` in `6.08s`) | Clean TypeScript compilation and Vite production bundle. |
| **Bounded Live CPCB Fetch + Normalizer** | **PASSED** | Fetched `63` raw records, normalized `52` records to `unit='aqi_subindex'`, `measurement_semantics='cpcb_subindex'`. |
| **Live API Smoke Suite (All Endpoints)** | **PASSED** (HTTP `200` on all 10 routes) | Verified Citywide AQI `90` (`Satisfactory`, `PM10`), Silk Board `95` (`Satisfactory`, `PM2.5`), rolling forecast NAQI across `48/48` points, derived `PM2.5/PM10` ratio `0.47`, and `standard_limit=null` in advisories. |
| **Headless Chrome Browser QA (All 8 Routes)** | **PASSED** (`0` console errors, `0` page errors, `0` failed API requests) | Verified Overview, Data Provenance Modal, Air Quality Map + Station Detail Modal, Ward Intelligence, Forecasts (+ `PM2.5 µg/m³` toggle), Why Is The Air Bad?, Health Alerts, Clean Routes, and Citizen Reports. |
