# SAANS Scientific & Data-Integrity Audit Report

**Audit Date:** 2 December 2026, 01:06 IST  
**Scope:** End-to-end verification of CPCB NAQI methodology, CO sub-index conversion, pollutant calculations, invalid/stale/outlier handling, citywide aggregation, dominant pollutant identification, IST timezone conversion, and measured vs. modelled vs. derived data provenance across backend and frontend.

---

## 1. Executive Summary

A full scientific and data-integrity audit of **SAANS** uncovered **9 concrete defects/gaps** across AQI breakpoint interpolation, ingestion normalization, citywide/station/timeseries aggregation, corridor spatial averaging, and UI freshness/timezone labeling. All 9 issues were remediated without changing UI layout or inventing unverified scientific assumptions, and **63 new/updated backend unit tests** were added (expanding the passing suite from `48` to **`111 passed, 0 failed`**).

---

## 2. Verification Matrix (8 Audit Criteria)

| # | Audit Area | Status After Audit & Fixes | Evidence / Verification |
| :-: | :--- | :--- | :--- |
| 1 | **CPCB NAQI Breakpoints** | **Verified & Fixed** | All 7 monitored parameters (`PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, `NH3`) match official CPCB India breakpoint tables (`NAQI_BREAKPOINTS` in `backend/app/services/aqi_engine.py`). Closed decimal dead zones between bands (`0.1` / `0.01` gaps). Official 8th CPCB parameter (`Pb` lead, 24h) is excluded cleanly because CPCB CAAQMS real-time feed omits it. |
| 2 | **CO Sub-Index Conversion** | **Verified & Fixed Across All Endpoints** | `normalize_co_reading()` & `sub_index_to_concentration()` convert `data.gov.in` `CO > 10.0` (observed `11.0–101.0` across 269 DB rows) from the 0–500 AQI sub-index scale to `mg/m³` equivalents, while Open-Meteo `mg/m³` forecasts (`convert_cpcb_co_subindex=False`) and `CO <= 10.0` evaluate directly. Fixed missing CO conversion in `/api/v1/stations/timeseries` (`41.12 -> 0.82 mg/m³`) and preserved conversion provenance in station `aqi_notes`. |
| 3 | **All 7 Pollutant Calculations** | **Verified & Parameterized** | `test_calculate_sub_index_all_seven_pollutants` verifies CPCB piecewise linear interpolation across all bands for `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, and `NH3`. Verified Open-Meteo CO conversion from `µg/m³` to `mg/m³` (`/ 1000.0`) in `open_meteo_service.py`, plus `overview.py` unit compatibility conversion when `CO` arrives in `µg/m³` or gases in `mg/m³`. |
| 4 | **Missing, Stale, Invalid, Negative & Outlier Handling** | **Verified & Fixed (Zero Silent Drops)** | Replaced silent `continue` drops and SQL-level blind averaging with explicit exclusion logging and structured warnings across `CPCBDataGovNormalizer`, `aqi_engine.py`, `overview.py`, `stations.py`, and `spatial.py`. Non-finite (`NaN`/`Inf`), negative (`< 0`), unparseable timestamps, incompatible units, and extreme physical outliers are rejected with recorded reasons. |
| 5 | **Citywide AQI Methodology** | **Verified & Hardened** | `GET /api/v1/overview/summary` aggregates only measurements matching the exact `latest_obs` timestamp (`2026-12-01T16:30:00Z`), requires `>= 3` valid pollutants including `PM2.5` or `PM10`, excludes individual corrupt/incompatible rows rather than averaging them in SQL, and flags partial cycle reporting (`9/12` stations) and staleness in `data_quality_warnings`. |
| 6 | **Dominant Pollutant Identification** | **Verified & Hardened** | Identifies maximum sub-index across eligible pollutants (`PM2.5` at sub-index `133` on Dec 1 live telemetry). Exact ties among maximum sub-indices are now explicitly documented in `calculation_notes`. |
| 7 | **IST Timestamp Consistency** | **Verified & Fixed** | Backend normalizes CPCB IST strings (`UTC+05:30`) to UTC (`CPCBDataGovNormalizer`) and stores timezone-aware UTC. Frontend (`formatTimestamp`, `AqiTrendChart.tsx`, `ForecastChart.tsx`, `ForecastsPage.tsx`) now explicitly normalizes naive ISO strings as UTC before converting to `Asia/Kolkata` and consistently appends `" IST"`. |
| 8 | **Measured vs Modelled vs Derived Distinction** | **Verified & Fixed** | Overview, Forecasts, Why Is Air Bad?, Health Alerts, Clean Routes, and Citizen Reports clearly distinguish `MEASURED` (CPCB), `MODELLED` (Open-Meteo/CAMS & weather), `DERIVED` (NAQI, $V_c$, $\text{PM}_{2.5}/\text{PM}_{10}$), `ESTIMATED` (geodesic routes/gaps), and `USER-SUBMITTED` (PostGIS citizen reports). Fixed `StationDetailModal`, `MonitoringMap`, and `MapExplorerPage` so outdated (`> 24h`) stations are no longer labeled `"LIVE"`. |

---

## 3. Issues Discovered, Corrections Applied & Evidence

### Issue 1: Decimal Dead Zones in CPCB Breakpoint Intervals (`aqi_engine.py`)
- **Finding:** `NAQI_BREAKPOINTS` in `backend/app/services/aqi_engine.py` used gapped table ranges `(0.0, 30.0, 0, 50)` followed by `(30.1, 60.0, 51, 100)` (`0.1` gaps on `PM2.5`, `PM10`, `NO2`, `SO2`, `O3`, `NH3`; `0.01` gaps on `CO`). Decimal averages falling inside gaps (e.g., `PM2.5 = 30.05` or `CO = 1.005`) returned `None` from `calculate_sub_index()` and were silently omitted from `sub_indices`.
- **Correction:** Added inter-band linear interpolation bridging (`c_hi < concentration < next_c_lo`) inside `calculate_sub_index()`, ensuring monotonic continuous coverage across all $\mathbb{R}_{\ge 0}$ while preserving exact CPCB integer bracket behavior.
- **Verification:** `test_calculate_sub_index_has_no_decimal_dead_zones` passes across 11 inter-band values (`PM2.5=30.05`, `60.05`, `90.05`, `CO=1.005`, etc.).

### Issue 2: Non-Finite (`NaN`/`Inf`) and Silent Exclusion Gaps (`aqi_engine.py` & `cpcb_datagov.py`)
- **Finding:** `NaN` bypassed `val < 0` checks in both `CPCBDataGovNormalizer` and `calculate_sub_index`; `Inf` saturated to sub-index `500`; negative values, missing `last_update` timestamps (silently replaced with `datetime.now(timezone.utc)`!), and unknown parameters were discarded silently.
- **Correction:**
  - Enforced `math.isfinite()` in `aqi_engine.py`, `cpcb_datagov.py`, `overview.py`, and `stations.py`.
  - Removed the `datetime.now(timezone.utc)` wall-clock fallback in `CPCBDataGovNormalizer` — records with missing/unparseable `last_update` are excluded with reason `"missing_or_invalid_timestamp"`.
  - Added physical sanity ceilings (`PHYSICAL_SANITY_CEILINGS`) and structured `"excluded_records"` + `"data_quality_warnings"` tracking in `CPCBDataGovNormalizer` and surfaced counts/warnings in `execute_cpcb_ingestion`.
  - `calculate_overall_aqi()` now appends explicit exclusion notes (`negative`, `non-finite`, `null`, `unsupported pollutant`), ceiling-cap warnings (`>500`), and dominant-pollutant tie disclosures into `notes`.

### Issue 3: Unconverted CO Sub-Indices in `/api/v1/stations/timeseries` (`stations.py`)
- **Finding:** While `overview.py` and `/api/v1/stations` converted `data.gov.in` `CO > 10.0` sub-indices to `mg/m³`, `GET /api/v1/stations/timeseries?pollutant=CO&hours=24` still aggregated raw integer sub-indices (`37.0`, `41.12`, `max=101.0`) labeled as `mg/m³`. Also, station `aqi_notes` lost the CO conversion note after `_extract_latest_station_pollutants` pre-converted `1.0 mg/m³`.
- **Correction:** Added `normalize_co_reading()` inside `get_station_timeseries` (`11–101` now serves `0.74–0.82 mg/m³` with explicit conversion count in `explanation`), extracted shared `_extract_latest_station_pollutants()`, and carried CO conversion notices into `StationResponse.aqi_notes` and `data_quality_warnings`.

### Issue 4: SQL Cycle Averaging & Mixed-Unit Overwrites (`overview.py`)
- **Finding:** `get_overview_summary()` used SQL `func.avg(StationMeasurement.value)` grouped by `(code, unit)`, which would average corrupt negative DB rows into citywide means and silently overwrite `pollutant_averages[code]` if two different units coexisted at `latest_obs`.
- **Correction:** Switched cycle aggregation in `overview.py` to per-row evaluation across the `latest_obs` cycle: excludes negative/non-finite readings individually with explicit `data_quality_warnings`, converts compatible mass units (`CO µg/m³ -> mg/m³`, gas `mg/m³ -> µg/m³`), rejects incompatible units (e.g., `ppb`) with explicit warnings, and exposes `data_quality_warnings` on `OverviewSummaryResponse` (including partial station participation such as `9 of 12 active stations reported`).

### Issue 5: Stale/Outdated Stations Masked as "LIVE" & Mixed Into Route Means (`stations.py`, `spatial.py`, Frontend)
- **Finding:** Auditing all 12 stations in Supabase revealed 9 stations at `2026-12-01T16:30:00Z` (`fresh`), 1 at `2026-11-29T08:30:00Z` (`City Railway Station`), and 2 at **`2026-10-18T06:30:00Z`** (**1,069 hours / 44+ days old**: `Kasturi Nagar` and `Hombegowda Nagar`). However:
  1. `StationResponse` had no per-station staleness status, so `MapExplorerPage`, `MonitoringMap`, and `StationDetailModal` labeled every station `"LIVE OBSERVATION"` / `"12 LIVE STATIONS"`.
  2. `stations.py` silently excluded parameters `> 24h` older than a station's latest parameter without explanation.
  3. `GET /api/v1/routes/compare` (`spatial.py`) averaged 44-day-old `Hombegowda Nagar` / `Kasturi Nagar` AQI values together with Dec 1 stations into corridor `mean_nearby_aqi`.
  4. `get_ward_coverage` hardcoded `"11 sparse regulatory monitors"` instead of `{len(stations)}` (`12`).
- **Correction:**
  - Added `data_freshness_status`, `observation_age_hours`, `is_stale`, and `data_quality_warnings` to `StationResponse` and surfaced per-station staleness badges in `StationDetailModal`, `MonitoringMap`, and `MapExplorerPage` (`9/12 FRESH STATIONS` vs outdated `OUTDATED` badges).
  - Updated `stations.py` to record explicit warnings whenever a parameter is excluded for `> 24h` timestamp gap.
  - Updated `compare_routes` (`spatial.py`) to exclude stations `> 24h` older than `latest_observation_time` from corridor `mean_nearby_aqi` / `mean_nearby_pm25` while listing excluded station names explicitly in `route.notes`.
  - Updated `get_ward_coverage` to interpolate `{len(stations)}`.

### Issue 6: Frontend Chart/Card IST Labels (`AqiTrendChart.tsx`, `ForecastChart.tsx`, `ForecastsPage.tsx`, `api.ts`)
- **Finding:** Chart axis and forecast card formatters formatted in `Asia/Kolkata` without the `" IST"` suffix, and `formatTimestamp()` did not normalize naive ISO strings as UTC before calling `new Date(...)`.
- **Correction:** Normalized naive ISO strings as UTC (`+ "Z"`) before converting to `Asia/Kolkata` and ensured `" IST"` appears consistently on `formatTimestamp`, `AqiTrendChart`, `ForecastChart`, and `ForecastsPage`.

---

## 4. Remaining Scientific Uncertainties & Upstream Limitations

1. **Upstream `CO <= 10.0` Ambiguity (`data.gov.in` Resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`):** Because CPCB's `data.gov.in` API omits explicit unit provenance on CO (`pollutant_unit` absent; empirical DB CO values range `11.0–101.0`), `normalize_co_reading` treats `CO > 10.0` as `0–500` CPCB sub-indices and `CO <= 10.0` as `mg/m³`. If a station on `data.gov.in` ever has ultra-clean CO with sub-index `<= 10` (`<= 0.2 mg/m³`), an integer `<= 10` cannot be distinguished mathematically from raw `mg/m³` without upstream schema metadata.
2. **Official CPCB Averaging Period Assumption:** Official CPCB NAQI prescribes **24-hour rolling averages** for `PM2.5`, `PM10`, `NO2`, `SO2`, `NH3` and **8-hour rolling averages** for `CO` and `O3`. SAANS relies on `data.gov.in` `avg_value` for CPCB (CPCB's real-time feed window) and computes Open-Meteo forecast NAQI on **hourly modelled projections** rather than 24h/8h rolling buffers; forecast AQI values therefore represent *instantaneous hourly CPCB-indexed projections*, not rolling 24h averages.
3. **Inter-Band Rounding Choice:** Official CPCB brochures print integer gaps (`0–30`, `31–60` -> `0–50`, `51–100`) while the continuous technical formula uses `[B_lo, B_hi]` without gaps. SAANS retains `(30.1, 60.0, 51, 100)` with continuous bridging (`<= 1` AQI point difference vs zero-gap boundaries in edge intervals).
4. **Absence of Lead (`Pb`) & Regulatory QA Calibration:** CPCB's 8th NAQI parameter (`Pb`, 24h filter-based sampling) is not available in real-time CAAQMS feeds. Raw sensor spikes below `PHYSICAL_SANITY_CEILINGS` or CPCB telemetry outages (`data.gov.in` late-night `ReadTimeout`) depend on upstream station QA/QC.
5. **Citywide Mean Method:** Citywide AQI is derived from citywide cycle arithmetic pollutant means (rather than median of station AQIs), and on `2026-12-01T16:30:00Z` reflects `9/12` active stations reporting in that cycle (explicitly disclosed in `data_quality_warnings`).

---

## 5. Verification Results (Post-Final Edit)

- **Backend `pytest -v`:** **`111 passed, 0 failed, 0 skipped`** in `1.63s` (including new unit suites in `tests/services/test_aqi_engine.py`, `tests/ingestion/test_cpcb.py`, `tests/api/test_overview.py`, `tests/api/test_stations.py`, `tests/api/test_timeseries.py`, `tests/api/test_intelligence_and_spatial.py`).
- **Frontend `oxlint`:** **`0 errors`**, `10` pre-existing `react(set-state-in-effect)` warnings (`79ms`).
- **Frontend Production Build (`tsc -b && vite build`):** Passed cleanly (`dist/index.html 1.05 kB`, CSS `23.94 kB`, JS `732.71 kB` in `1.91s`).
- **Live Server Checks Against Supabase DB (`http://127.0.0.1:8000`):**
  - `GET /api/v1/overview/summary`: AQI `133` (`Moderate`, dominant `PM2.5`), `CO: 0.82 mg/m³` (sub-index `41`), warning `Partial latest-cycle station coverage: 9 of 12 active stations reported at 2026-12-01T16:30:00+00:00.`
  - `GET /api/v1/stations/timeseries?pollutant=CO&hours=24`: `0.74 mg/m³` (`09:00Z`) and `0.82 mg/m³` (`16:00Z`), explicitly noting `Converted 9 CPCB CO sub-index reading(s) (>10) to mg/m³ equivalents.`
  - `GET /api/v1/stations`: `Silk Board` (`217 Poor`, `fresh`), `Kasturi Nagar` (`98 Satisfactory`, `outdated`, warning `Station observations are OUTDATED (1069.1h old).`).
  - `GET /api/v1/routes/compare?origin=Koramangala&destination=Hebbal`: `mean_nearby_aqi: 146.0` on both corridors, explicitly excluding outdated `Hombegowda Nagar`, `City Railway Station`, and `Kasturi Nagar` in `route.notes`.
