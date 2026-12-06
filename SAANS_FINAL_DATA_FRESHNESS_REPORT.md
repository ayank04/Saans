# SAANS — Final Data Freshness Report

**Timestamp of Live Audit Run:** 2026-12-06T07:18:10Z (12:48:10 PM IST)  
**Display Freshness Standard:** SAANS Unified 4-Tier Classification (`DATA_STALENESS_HOURS = 3.0`)

| Freshness Tier | Observation Age | `is_stale` Flag | UI Treatment |
| :--- | :--- | :--- | :--- |
| **Fresh** | `0–3h` | `false` | Shown normally in cards, charts, and summaries |
| **Delayed** | `>3–24h` | `true` | Shown with amber `DELAYED (>3–24h)` notice |
| **Stale** | `>24–72h` | `true` | Shown with prominent orange `STALE (>24–72h)` badge |
| **Outdated** | `>72h` | `true` | Hidden from live current numeric displays (`Outdated (>72h)`) |
| **Unavailable** | Missing timestamp | `true` | Displays `Unavailable` / hides dependent advisories & comparisons |

---

## 1. Source-by-Source Freshness Verification

### 1.1 CPCB Ground Network (`data.gov.in` Resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`)
- **Latest Citywide Observation Timestamp:** `2026-12-06T06:30:00Z` (**6 Dec 2026, 12:00 PM IST**)
- **Latest Database Ingestion Timestamp:** `2026-12-06T07:17:43.218050Z`
- **Observation Age:** `0.80 hours` (`Fresh 0–3h`)
- **Reporting Stations in Latest Cycle:** `9 / 12` active CPCB stations
  - **Fresh reporting stations (9):** BTM Layout, Bapuji Nagar, City Railway Station, Hebbal, Jayanagar 5th Block, Peenya (`CPCB`), RVCE-Mailasandra, Shivapura Peenya, Silk Board.
  - **Outdated non-reporting stations (3):**
    - `Sanegurava Halli, Bengaluru - KSPCB`: `110.8h` old (`Outdated >72h`)
    - `Hombegowda Nagar, Bengaluru - KSPCB`: `1176.8h` old (`Outdated >72h`)
    - `Kasturi Nagar, Bengaluru - KSPCB`: `1176.8h` old (`Outdated >72h`)
  - **Upstream Investigation Result:** Live query against `api.data.gov.in` without city filter returned `182` records across Karnataka containing those exact `9` Bengaluru stations and `0` rows for `Sanegurava Halli`, `Hombegowda Nagar`, or `Kasturi Nagar`. Absence is confirmed upstream.
- **Citywide Derived CPCB NAQI:** `92` (**Satisfactory**), Dominant Pollutant: `PM10`, Measurement Semantics: `cpcb_subindex` (`0–500` sub-index scale).

### 1.2 OpenAQ API v3 (`https://api.openaq.org/v3/`)
- **Status:** Operational & isolated supplementary feed (excluded from CPCB NAQI)
- **Active OpenAQ Locations:** `16` total (`14` CPCB/KSPCB reference feeds — `12` co-located with primary CPCB sites + `2` non-overlapping reference feeds — and `2` independent AirGradient community monitors; `16` distinct physical stations citywide across both networks)
- **Latest Citywide OpenAQ Observation:** `2026-12-06T05:00:00Z` (`10:30 AM IST`)
- **Per-Sensor Freshness:** Evaluated independently per pollutant row using `evaluate_data_freshness`. Mixed-age stations (e.g., BTM Layout OpenAQ mirror `openaq_5548` reporting `14.1h` `DELAYED` sensors alongside any `>72h` outdated sensor) display per-sensor tier badges and hide `>72h` numerics from live summaries.
- **CO Unit Validation:** Sub-20 ppb CO values (e.g. `1.14 ppb` on `openaq_5548` sensor `#12235356`) are preserved verbatim in DB, excluded from numeric display in normal UI views, and annotated with upstream unit-check warnings.

### 1.3 Open-Meteo Weather & CAMS Forecasts
- **Weather (`weather_observations`):** Refreshed automatically each scheduler cycle; modelled meteorological context (Temperature, Humidity, Wind Speed, Direction, Boundary Layer Height) explicitly labeled `MODELLED METEOROLOGY`.
- **Hourly Forecasts (`GET /api/v1/forecasts/hourly?hours=120`):** Returned **`110` valid hourly intervals** ending `2026-12-10T20:00:00Z` with **`0` trailing empty/null points** (`null_points=0`). Modelled NAQI uses trailing CPCB rolling `24h` (`>=16h`) / `8h` (`>=6h`) windows without XGBoost ML claims.

### 1.4 Embedded Background Scheduler & Database Integrity
- **Scheduler Runtime State (`/api/v1/ingestion/status`):**
  - `enabled`: `true`
  - `is_running`: `true`
  - `interval_seconds`: `900` (15 minutes)
  - `last_run_status`: `"completed"` (`2026-12-06T07:17:40.668890Z` -> `2026-12-06T07:17:50.461826Z`)
  - `last_records_inserted`: `47` (`last_records_skipped`: `0`)
  - `status_note`: `"Embedded periodic scheduler active (every 15 min)."`
- **PostgreSQL / PostGIS Integrity (`station_measurements`):**
  - Alembic Revision: `e7f2c9a1d412` (head)
  - Total Persisted Measurements: `2,095`
  - Duplicate `(station_id, pollutant_id, observation_timestamp, source)` keys: `0`
  - Negative values: `0`
  - Null values: `0`
