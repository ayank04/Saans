# SAANS — OpenAQ v3 Integration & Verification Report

**Date:** 6 December 2026  
**Database Revision:** `e7f2c9a1d412 (head)` (`backend/alembic/versions/e7f2c9a1d412_add_openaq_provenance_columns.py`)  
**Status:** Verified End-to-End (API Connectivity, Isolated Ingestion, Deduplication, CPCB AQI Isolation, Frontend UI, Unit Tests)

---

## 1. Executive Summary

OpenAQ API v3 (`https://api.openaq.org/v3/`) is now integrated into SAANS as an **isolated, supplementary physical-concentration data source**.

- **Physical Concentrations Preserved:** OpenAQ measurements are stored and served in their native sensor units (`µg/m³` and `ppb`) with `measurement_semantics = "openaq_concentration"`.
- **Zero Sub-Index Mixing:** OpenAQ readings are never converted into CPCB sub-indices and are strictly excluded from CPCB citywide AQI, ward-level CPCB coverage, and route-exposure sub-index calculations.
- **Live Bengaluru Coverage Verified:** Out of `26` OpenAQ locations returned within `bbox=77.35,12.75,77.85,13.20`, `16` locations active within the last 60 days (`OPENAQ_LOCATION_MAX_AGE_DAYS=60`) were ingested (`82` deduplicated pollutant records). `10` inactive/retired locations (including 2018/2022/2025 sites and `1` location with `datetimeLast=None`) were skipped cleanly.

---

## 2. Live OpenAQ v3 API Discovery Results

### 2.1 Supported Parameters (`GET /v3/parameters?limit=100`)

HTTP `200` (`44` total OpenAQ parameters inspected). Supported target pollutant mappings present in OpenAQ v3:

| Parameter | OpenAQ `parameter.id` | Unit (`parameter.units`) | Display Name |
| --- | --- | --- | --- |
| `pm10` | `1` | `µg/m³` | `PM10` |
| `pm25` | `2` | `µg/m³` | `PM2.5` |
| `o3` | `3`, `10`, `32` | `µg/m³`, `ppm`, `ppb` | `O₃ mass`, `O₃`, `O₃` |
| `co` | `4`, `8`, `102` | `µg/m³`, `ppm`, `ppb` | `CO mass`, `CO`, `CO` |
| `no2` | `5`, `7`, `15` | `µg/m³`, `ppm`, `ppb` | `NO₂ mass`, `NO₂`, `NO₂` |
| `so2` | `6`, `9`, `101` | `µg/m³`, `ppm`, `ppb` | `SO₂ mass`, `SO₂`, `SO₂` |
| `nh3` | *(Not present)* | — | Not exposed in OpenAQ v3 `/parameters` |

### 2.2 Bengaluru Bounding Box Coverage (`bbox=77.35,12.75,77.85,13.20`)

HTTP `200` (`26` locations total):

- **Ingested Active Locations (`16` within 60-day window):**
  - `14` CPCB / KSPCB reference stations mirrored via OpenAQ (`5548`, `5574`, `5607`, `5644`, `6973`, `6974`, `6975`, `6983`, `6984`, `3409312`, `3409385`, `3409388`, `3409393`, `3409434`)
  - `2` AirGradient community partner monitors (`6146655` Bellandur, `6206921` Koramangala)
- **Excluded / Inactive Locations (`10` skipped before `/latest` fetch):**
  - `5` retired 2018 CPCB/KSPCB mirrors (`412`, `594`, `797`, `2589`, `2592`; `datetimeLast` in Feb 2018)
  - `1` retired 2022 `caaqm` mirror (`5547`; `datetimeLast = 2022-08-02T05:15:00Z`)
  - `1` unreporting `HabitatMap` entry (`229473`; `datetimeLast = None`)
  - `1` inactive 2025 `AirGradient` sensor (`2498781`; `datetimeLast = 2025-05-19T02:00:00Z`)
  - `2` older 2026 `AirGradient` sensors outside the 60-day window (`6119271` Kumaraswamy Layout `2026-04-23T06:00:00Z`, `6514356` Malleswaram `2026-08-30T06:00:00Z`)

### 2.3 Active Ingested Stations & Latest Stored Observations

Captured directly from `GET /api/v1/stations?source=openaq`:

| Station ID | Name | Provider | Coords (Lat, Lon) | Latest Observation (UTC) | Stored Physical Pollutants (Value, Unit, Sensor ID) |
| --- | --- | --- | --- | --- | --- |
| `openaq_5548` | BTM Layout, Bengaluru - CPCB | `CPCB` | `12.9135218, 77.5950804` | `2026-12-05T17:15:00Z` | `PM2.5` `33.84 µg/m³` (`12235361`), `PM10` `88.2 µg/m³` (`12235360`), `NO2` `18.87 ppb` (`12235358`), `SO2` `61.06 ppb` (`12235363`), `CO` `1.14 ppb` (`12235356`), `O3` `18.18 µg/m³` (`12235359`) |
| `openaq_5574` | City Railway Station, Bengaluru - KSPCB | `CPCB` | `12.9756843, 77.5660749` | `2026-12-05T17:00:00Z` | `SO2` `15.65 ppb` (`12235378`), `PM10` `102.32 µg/m³` (`12235377`), `NO2` `31.91 ppb` (`12235376`), `CO` `2.02 ppb` (`12235374`) |
| `openaq_5607` | Peenya, Bengaluru - CPCB | `CPCB` | `13.0270199, 77.494094` | `2026-12-04T15:30:00Z` | `O3` `25.57 µg/m³` (`12235368`), `SO2` `6.36 ppb` (`12235372`), `CO` `0.64 ppb` (`12235365`), `NO2` `23.29 ppb` (`12235367`), `PM2.5` `40.9 µg/m³` (`12235370`), `PM10` `81.34 µg/m³` (`12235369`) |
| `openaq_5644` | Sanegurava Halli, Bengaluru - KSPCB | `CPCB` | `12.990328, 77.5431385` | `2026-12-03T08:30:00Z` | `SO2` `4.72 ppb` (`12235384`), `PM10` `57.06 µg/m³` (`12235382`), `NO2` `18.33 ppb` (`12235381`), `CO` `0.33 ppb` (`12235379`) |
| `openaq_6973` | Jayanagar 5th Block, Bengaluru - KSPCB | `CPCB` | `12.920984, 77.584908` | `2026-12-05T17:15:00Z` | `PM2.5` `57.0 µg/m³` (`12235267`), `PM10` `106.0 µg/m³` (`12235266`), `NO2` `21.1 ppb` (`12235264`), `SO2` `12.0 ppb` (`12235269`), `CO` `0.49 ppb` (`12235262`), `O3` `16.15 µg/m³` (`12235265`) |
| `openaq_6974` | Bapuji Nagar, Bengaluru - KSPCB | `CPCB` | `12.951913, 77.539784` | `2026-12-05T17:15:00Z` | `NO2` `25.2 ppb` (`12235237`), `SO2` `30.4 ppb` (`12235242`), `CO` `0.16 ppb` (`12235235`), `O3` `32.2 µg/m³` (`12235238`), `PM10` `51.0 µg/m³` (`12235239`), `PM2.5` `20.0 µg/m³` (`12235240`) |
| `openaq_6975` | Silk Board, Bengaluru - KSPCB | `CPCB` | `12.917348, 77.622813` | `2026-12-05T17:30:00Z` | `CO` `0.77 ppb` (`12235280`), `SO2` `9.9 ppb` (`12235287`), `NO2` `32.9 ppb` (`12235282`), `PM10` `186.0 µg/m³` (`12235284`), `PM2.5` `55.0 µg/m³` (`12235285`), `O3` `18.87 µg/m³` (`12235283`) |
| `openaq_6983` | Hombegowda Nagar, Bengaluru - KSPCB | `CPCB` | `12.938539, 77.5901` | `2026-11-26T12:30:00Z` | `PM2.5` `17.0 µg/m³` (`12235258`), `NO2` `46.5 ppb` (`12235255`), `SO2` `6.4 ppb` (`12235260`), `CO` `0.76 ppb` (`12235253`), `O3` `10.64 µg/m³` (`12235256`), `PM10` `69.0 µg/m³` (`12235257`) |
| `openaq_6984` | Hebbal, Bengaluru - KSPCB | `CPCB` | `13.029152, 77.585901` | `2026-12-05T17:15:00Z` | `PM2.5` `41.0 µg/m³` (`12235249`), `PM10` `116.0 µg/m³` (`12235248`), `SO2` `33.0 ppb` (`12235251`), `CO` `0.73 ppb` (`12235244`), `O3` `35.0 µg/m³` (`12235247`), `NO2` `24.6 ppb` (`12235246`) |
| `openaq_3409312` | BWSSB Kadabesanahalli, Bengaluru - CPCB | `CPCB` | `12.9352049, 77.6814488` | `2026-10-11T10:30:00Z` | `PM2.5` `46.55 µg/m³` (`14406995`), `CO` `0.94 ppb` (`14406990`), `SO2` `9.35 ppb` (`14406996`), `PM10` `69.9 µg/m³` (`14411592`), `O3` `11.0 µg/m³` (`14406994`), `NO2` `20.68 ppb` (`14406992`) |
| `openaq_3409385` | RVCE-Mailasandra, Bengaluru - KSPCB | `CPCB` | `12.921418, 77.502466` | `2026-12-05T17:15:00Z` | `PM2.5` `88.02 µg/m³` (`12237573`), `PM10` `100.6 µg/m³` (`12237572`), `NO2` `17.15 ppb` (`12237570`), `SO2` `9.52 ppb` (`12237575`), `CO` `2.39 ppb` (`12237568`), `O3` `50.75 µg/m³` (`12237571`) |
| `openaq_3409388` | Kasturi Nagar, Bengaluru - KSPCB | `CPCB` | `13.003872, 77.664217` | `2026-11-20T21:00:00Z` | `CO` `1.01 ppb` (`12237595`), `NO2` `25.83 ppb` (`12237597`), `PM10` `78.09 µg/m³` (`12237599`), `O3` `25.54 µg/m³` (`12237598`), `PM2.5` `38.71 µg/m³` (`12237600`), `SO2` `11.19 ppb` (`12237602`) |
| `openaq_3409393` | Shivapura_Peenya, Bengaluru - KSPCB | `CPCB` | `13.0246342, 77.5080115` | `2026-12-05T17:30:00Z` | `O3` `24.44 µg/m³` (`12237643`), `CO` `1.23 ppb` (`12237640`), `NO2` `23.65 ppb` (`12237642`), `PM10` `119.45 µg/m³` (`12237644`), `PM2.5` `25.44 µg/m³` (`12237645`), `SO2` `3.12 ppb` (`12237647`) |
| `openaq_3409434` | Jigani, Bengaluru - KSPCB | `CPCB` | `12.7816279, 77.6299145` | `2026-12-05T06:15:00Z` | `NO2` `19.01 ppb` (`12243005`), `CO` `0.55 ppb` (`12243003`), `O3` `18.2 µg/m³` (`12243006`), `PM2.5` `25.81 µg/m³` (`12243008`), `PM10` `54.6 µg/m³` (`12243007`), `SO2` `17.59 ppb` (`12243010`) |
| `openaq_6146655` | Bellandur | `AirGradient` | `12.9178128, 77.6955288` | `2025-12-10T06:00:00Z` *(PM2.5 sensor; location telemetry updates via auxiliary sensors up to `2026-12-06T05:00:00Z`)* | `PM2.5` `133.28366394043 µg/m³` (`14754075`) |
| `openaq_6206921` | Koramangala | `AirGradient` | `12.9370223, 77.6115928` | `2026-12-06T05:00:00Z` | `PM2.5` `65.2 µg/m³` (`15203555`) |

---

## 3. Architecture & Changes Implemented

### 3.1 Database Schema & Provenance Preservation
- Added optional provenance columns without altering or migrating existing CPCB rows:
  - `MonitoringStation.provider` (`String(128)`, nullable)
  - `StationMeasurement.source_location_id` (`String(64)`, nullable)
  - `StationMeasurement.source_sensor_id` (`String(64)`, nullable)
  - `StationMeasurement.source_provider` (`String(128)`, nullable)
- Applied migration `e7f2c9a1d412_add_openaq_provenance_columns.py` cleanly via `alembic upgrade head`.
- Reused `uq_station_pollutant_time` (`station_id`, `pollutant`, `observation_timestamp`) and OpenAQ `external_id = f"openaq_{location_id}"` to guarantee idempotent deduplication across repeated runs and zero collisions with `cpcb_datagov` station records.

### 3.2 Fetcher, Normalizer, Pipeline & Engine Safety
- **`backend/app/core/config.py`**: Added `OPENAQ_ENABLED=True`, `OPENAQ_BENGALURU_BBOX="77.35,12.75,77.85,13.20"`, `OPENAQ_MAX_LOCATIONS=25`, `OPENAQ_LOCATION_MAX_AGE_DAYS=60`.
- **`backend/app/services/aqi_engine.py`**: Registered `SEMANTICS_OPENAQ_CONCENTRATION = "openaq_concentration"` in `CONCENTRATION_SEMANTICS` and enforced rejection of mixed `"aqi_subindex"` and gas concentration units (`"ppb"`, `"ppm"`).
- **`backend/app/ingestion/sources/openaq.py`**: Implemented OpenAQ v3 `/parameters` and `/locations` (`bbox` + active age filter + `max_locations` cap + `X-API-Key` header + `401/403/429` error handling) paired with `/locations/{id}/latest`.
- **`backend/app/ingestion/normalizers/openaq.py`**: Mapped `sensorsId` from location sensor catalogs (supporting both OpenAQ v3 `/latest` format and legacy flattened payloads), preserved original units/values/UTC timestamps/sensor IDs/provider, excluded negative/non-finite/unsupported parameters with explicit warnings, and deduplicated multi-sensor pollutants per location by newest timestamp.
- **`backend/app/ingestion/pipeline.py` & `backend/app/services/ingestion_service.py`**: Added shared `_persist_normalized_station_data` and `execute_openaq_ingestion` guarded by dedicated advisory lock `OPENAQ_ADVISORY_LOCK_ID = 84729104`. Scoped primary freshness reporting to `cpcb_datagov` plus an optional `openaq` supplementary status block.
- **`backend/app/api/v1/ingestion.py` & `backend/app/schemas/ingestion.py`**: Exposed `POST /api/v1/ingestion/openaq/trigger` and `openaq` status metadata on `GET /api/v1/ingestion/status`.

### 3.3 Strict CPCB Isolation Across Endpoints & Scheduler
- **Overview (`backend/app/api/v1/overview.py`)**: `citywide_aqi` and `active_stations_count` filter strictly to `source == "cpcb_datagov"`. OpenAQ contributes only `supplementary_openaq_stations_count`.
- **Stations (`backend/app/api/v1/stations.py`)**: Supports `?source=openaq` / `?source=cpcb_datagov`. OpenAQ stations explicitly return `aqi=None`, `aqi_category=None`, `dominant_pollutant=None`, `can_calculate_aqi=False`, `measurement_semantics="openaq_concentration"`, `provider`, `source_location_id`, and `source_resource_id` (`openaq:v3:loc:{loc}:sensor:{sensor}`).
- **Spatial (`backend/app/api/v1/spatial.py`)**: Ward coverage and clean route corridor scoring remain restricted to `cpcb_datagov` stations.
- **Scheduler (`backend/app/scheduler.py`)**: Runs OpenAQ ingestion independently after CPCB + Open-Meteo inside guarded exception blocks so an OpenAQ API outage or rate limit never interrupts core CPCB or Open-Meteo cycles.

### 3.4 Frontend Separation & Attribution
- Updated `frontend/src/types/dashboard.ts`, `frontend/src/services/api.ts`, `frontend/src/components/layout/AppHeader.tsx`, `frontend/src/pages/OverviewPage.tsx`, `frontend/src/pages/MapExplorerPage.tsx`, `frontend/src/components/dashboard/MonitoringMap.tsx`, and `frontend/src/components/dashboard/StationDetailModal.tsx`.
- OpenAQ stations render with distinct sky-blue styling, `OPENAQ` / `Physical Conc.` badges, native concentration units (`µg/m³` / `ppb`), `OpenAQ (<Provider>)` labels, sensor IDs, and explicit provenance notes instead of synthetic CPCB sub-indices.

---

## 4. Verification Summary

| Check | Result | Observed Output / Notes |
| --- | --- | --- |
| Alembic Migration (`alembic current`) | Passed | `e7f2c9a1d412 (head)` |
| Backend Unit & Integration Suite (`pytest tests/ -v`) | Passed | `223 passed, 0 failed` (`3.33s`) |
| Frontend Lint (`npx oxlint .`) | Passed | `0 errors` (`10` pre-existing `react(set-state-in-effect)` warnings) |
| Frontend Build (`tsc -b && vite build`) | Passed | Built in `666ms` |
| Live Trigger Run #1 (`POST /api/v1/ingestion/openaq/trigger`) | Passed | `status="completed"`, `locations_fetched=16`, `records_accepted=82`, `records_inserted=82`, `records_skipped_as_duplicates=0`, excluded `88` unsupported sensor records |
| Live Trigger Dedup Check (`POST /api/v1/ingestion/openaq/trigger`) | Passed | `status="completed"`, `locations_fetched=16`, `records_accepted=82`, `records_inserted=0`, `records_skipped_as_duplicates=82` |
| CPCB Overview Isolation (`GET /api/v1/overview/summary`) | Passed | `citywide_aqi=90` (`Satisfactory`), `dominant_pollutant="PM10"`, `measurement_semantics="cpcb_subindex"`, `active_stations_count=12`, `supplementary_openaq_stations_count=16` |
| OpenAQ Station Payload (`GET /api/v1/stations?source=openaq`) | Passed | `16` OpenAQ stations (`28` total across `12` CPCB + `16` OpenAQ); all OpenAQ stations have `aqi=null`, `can_calculate_aqi=false`, `measurement_semantics="openaq_concentration"` |
| Ingestion Status (`GET /api/v1/ingestion/status`) | Passed | `openaq={"enabled": true, "latest_observation_time": "2026-12-06T05:00:00Z", "last_run_status": "completed"}` |
| Headless Chrome Playwright UI QA | Passed | `0` console errors, `0` page errors; verified Overview supplementary summary, Provenance modal (`OpenAQ v3 Supplementary Monitors`), Map Explorer `OpenAQ (Physical)` filter + `Koramangala` card (`Physical Conc.`), and `StationDetailModal` (`OPENAQ PHYSICAL`, `Physical Concentrations`, `OpenAQ (AirGradient)`, `Sensor #15203555`, `µg/m³`) |
