# SAANS — OpenAQ Data-Quality Audit Report

**Date:** 6 December 2026  
**Scope:** Scientific & provenance audit of OpenAQ v3 ingestion, unit integrity, per-sensor freshness, reference-station mirroring disclosure, UI representation, and CPCB NAQI isolation (zero changes to CPCB AQI formulas or silent unit conversions).

---

## 1. Executive Summary

Following activation of OpenAQ v3 (`https://api.openaq.org/v3/`) for Bengaluru, a focused audit of raw sensor metadata, live API payloads, database records, and UI views uncovered **four critical data-quality issues**:

1. **Unusually Low OpenAQ CO Values Tagged in `ppb` (`parameter.id = 102`):** Active 2025–2026 CPCB sensors exposed through OpenAQ report urban CO between `0.16` and `2.39 ppb` (`summary.max = 3.87–5.48`). Ambient urban CO is typically hundreds to thousands of ppb (`~200–3,500 ppb`). These magnitudes match `mg/m³` or `ppm` mislabeled upstream as `ppb` (`~1000×` discrepancy). Values are now preserved verbatim (`value`, `"ppb"`) and explicitly flagged without silent conversion.
2. **Location-Level Freshness Masking Dead Pollutant Sensors:** `Bellandur` (`6146655`, AirGradient) advertises `datetimeLast.utc = 2026-12-06T06:00:00Z` because auxiliary telemetry (`relativehumidity`, `temperature`, `um003`) continues reporting, even though its sole pollutant sensor `PM2.5` (`#14754075`) stopped on `2025-12-10T06:00:00Z` (`~8,664.47h` / ~1 year outdated). Multi-pollutant CPCB mirrors also exhibit inter-sensor lag (e.g., `Jigani` `SO2` stopped `2026-10-23T14:45:00Z`, `1,047.72h` outdated, while `PM2.5/PM10/CO` updated `2026-12-05`).
3. **Co-Located Mirror Overlap vs Independent Monitors:** Out of `16` active OpenAQ locations, **`14` are CPCB/KSPCB reference stations** mirrored through OpenAQ (`12` duplicate the exact physical stations and coordinates already in primary `cpcb_datagov`; `2`—`BWSSB Kadabesanahalli` and `Jigani`—are CPCB/KSPCB sites absent from the active primary subset), leaving only **`2` independent community monitors** (`AirGradient`: `Bellandur` and `Koramangala`). Across `28` database station records (`12` CPCB primary + `16` OpenAQ), Bengaluru has **`16` distinct physical sites**.
4. **Community Sensor Placement Context (`Koramangala`):** Raw OpenAQ location metadata for `Koramangala` (`6206921`) records `owner.name = "Bangalore - Koramangala Indoor"`, indicating indoor placement rather than ambient outdoor air.

All findings were mitigated cleanly across normalizer diagnostics, API schemas/responses, UI disclosures/badges, and automated tests while preserving CPCB citywide AQI calculations untouched.

---

## 2. Raw Evidence & Detailed Findings

### 2.1 OpenAQ CO Parameter IDs & Low `ppb` Anomaly

OpenAQ `/v3/parameters?limit=100` defines CO across three parameter IDs: `4` (`µg/m³`, `"CO mass"`), `8` (`ppm`, `"CO"`), and `102` (`ppb`, `"CO"`). Live inspection of `/locations/{id}`, `/sensors/{id}`, and `/locations/{id}/latest` across Bengaluru's `14` active CPCB/KSPCB locations shows:

| Location | Legacy 2022 Sensor (`parameter.id = 4`, `µg/m³`) | Active 2025–2026 Sensor (`parameter.id = 102`, `ppb`) | Sensor Historical Summary (`min` / `avg` / `max`) | Assessment |
| --- | --- | --- | --- | --- |
| BTM Layout (`5548`) | `#14657`: `400.0 µg/m³` | `#12235356`: `1.14 ppb` | `0.0 / 0.624 / 5.08` | Numerical scale matches `~0.4–1.1 mg/m³` / `ppm`; labeled `ppb` (~1,000× low) |
| City Railway Stn (`5574`) | `#14779`: `1420.0 µg/m³` | `#12235374`: `2.02 ppb` | — | Numerical scale matches `~1.4–2.0 mg/m³` / `ppm`; labeled `ppb` |
| Peenya (`5607`) | `#15270`: `630.0 µg/m³` | `#12235365`: `0.64 ppb` | — | Numerical scale matches `~0.6 mg/m³` / `ppm`; labeled `ppb` |
| Silk Board (`6975`) | `#20171`: `590.0 µg/m³` | `#12235280`: `0.77 ppb` | `0.0 / 0.160 / 5.48` | Numerical scale matches `~0.16–5.48 mg/m³` / `ppm`; labeled `ppb` |
| Hebbal (`6984`) | `#20224`: `610.0 µg/m³` | `#12235244`: `0.73 ppb` | — | Suspected upstream `mg/m³` / `ppm` tagged under `parameter.id = 102` |
| RVCE-Mailasandra (`3409385`) | *(None)* | `#12237568`: `2.39 ppb` | `0.0 / 0.836 / 3.87` | Suspected upstream `mg/m³` / `ppm` tagged under `parameter.id = 102` |
| Other active CPCB mirrors (`5644`, `6973`, `6974`, `6983`, `3409312`, `3409388`, `3409393`, `3409434`) | *(2022 `µg/m³`, some decimal e.g. `0.66–2.19`)* | `0.16 – 1.23 ppb` | — | All 14 stations report `< 3 ppb` CO in active `pid=102` sensors |

*(Corroboration: non-target `nox` sensors at the exact same CPCB locations report `0.014–0.043 ppb`, consistent with systemic upstream `ppm` vs `ppb` unit distortion on the OpenAQ v3 CPCB feed.)*

**Action Taken (Zero Silent Conversion):**
- Implemented `evaluate_openaq_unit_warning` in `backend/app/ingestion/normalizers/openaq.py`.
- Any OpenAQ `CO` reading in `ppb` below `20.0 ppb` retains its exact value and `"ppb"` unit verbatim, while populating `PollutantReading.unit_warning`, station `data_quality_warnings`, normalizer warnings (`questionable_unit_flagged`), and an inline amber `Unit Notice:` banner on `StationDetailModal`, `CO UNIT CHECK` badge on `MapExplorerPage`, and warning row in `MonitoringMap` popups.
- Missing unit metadata now stores `"unknown"` (`missing_unit_metadata` warning) rather than assuming `"µg/m³"`.

---

### 2.2 Per-Sensor Freshness vs Location-Level Freshness

Raw sensor inspection identified significant per-sensor timestamp divergence hidden behind location `datetimeLast`:

- **`Bellandur` (`6146655`, AirGradient):** Location `datetimeLast` = `2026-12-06T06:00:00Z` (because `relativehumidity`, `temperature`, `um003` kept ticking), whereas `PM2.5` (`#14754075`) stopped on `2025-12-10T06:00:00Z` (`8,664.47h` old -> `outdated`) and `pm1` (`#14754074`) also stopped on `2025-12-10T06:00:00Z`.
- **`Jigani` (`3409434`, CPCB/KSPCB):** `PM2.5`, `PM10`, `NO2`, `CO`, `O3` updated `2026-12-05T06:15:00Z`, while `SO2` (`#12243010`) stopped on `2026-10-23T14:45:00Z` (`1,047.72h` old -> `outdated`, >43 days behind station latest).
- **`Peenya` (`5607`, CPCB):** `PM10` (`#12235369`) stopped `2026-12-02T06:15:00Z` while sibling target sensors updated `2026-12-04T15:30:00Z`.
- **`Shivapura_Peenya` (`3409393`, KSPCB):** `SO2` (`#12237647`) stopped `2026-12-03T13:15:00Z` while siblings updated `2026-12-05T17:30:00Z`.
- **`Hebbal` (`6984`, KSPCB):** `NO2` (`#12235246`) lagged at `2026-12-04T05:30:00Z` vs `2026-12-05T17:15:00Z`.
- **`Bapuji Nagar` (`6974`, KSPCB):** `PM2.5` (`#12235240`) & `PM10` (`#12235239`) updated `2026-12-05T14:00:00Z` vs `17:15:00Z`.
- **`Koramangala` (`6206921`, AirGradient):** Target `PM2.5` (`#15203555`) is fresh (`2026-12-06T05:00:00Z` stored / `06:00:00Z` live), with owner metadata `"Bangalore - Koramangala Indoor"` flagged (`indoor_owner_flagged`).

**Action Taken:**
- Added `data_freshness_status`, `observation_age_hours`, and `is_stale` on `PollutantReading` (`backend/app/schemas/station.py` + `backend/app/api/v1/stations.py`).
- `_build_station_response` derives station timestamps strictly from valid target pollutant sensors (ignoring non-pollutant auxiliary telemetry) and emits `"Per-sensor staleness: <POLLUTANT> ... lags >24h behind newest station sensor"` warnings.
- Updated `MapExplorerPage`, `MonitoringMap` popups, and `StationDetailModal` to visibly tag every stale/outdated pollutant (`OUTDATED PM2.5`, `STALE (13.24h)`, amber/orange borders, and IST timestamps).

---

### 2.3 Reference Mirrors vs Independent Community Monitors & Physical Overlap

| Classification | Count | Station IDs / Notes |
| --- | --- | --- |
| Primary `cpcb_datagov` Regulatory Stations | `12` | Drives CPCB Citywide NAQI (`0–500` Sub-Index scale) |
| OpenAQ CPCB/KSPCB Mirrors Overlapping Primary (`mirrors_station_id != null`) | `12` | `openaq_5548`, `5574`, `5607`, `5644`, `6973`, `6974`, `6975`, `6983`, `6984`, `3409385`, `3409388`, `3409393` — identical names & GPS coordinates to primary CPCB stations |
| OpenAQ CPCB/KSPCB Stations Absent From Active Primary Subset | `2` | `openaq_3409312` (`BWSSB Kadabesanahalli`), `openaq_3409434` (`Jigani`) |
| Independent OpenAQ Community Monitors (`AirGradient`) | `2` | `openaq_6146655` (`Bellandur`, `PM2.5` outdated), `openaq_6206921` (`Koramangala`, indoor owner label) |
| **Total Database Feeds vs Distinct Physical Stations** | `28 feeds` / **`16` distinct sites** | `12 + 16 - 12 = 16` distinct physical monitoring locations |

**Action Taken:**
- Added `openaq_station_type` (`"reference_mirror"` vs `"community_monitor"`), `mirrors_station_id`, `station_provenance_note`, and `StationListResponse` breakdown counters (`openaq_reference_mirror_count=14`, `openaq_overlaps_primary_count=12`, `openaq_community_count=2`, `distinct_physical_stations_count=16`).
- Updated `OverviewPage`, `AppHeader` Provenance modal, `MapExplorerPage` (source filter incl. `AirGradient Community` + `CPCB MIRROR` / `COMMUNITY MONITOR` badges + `Same physical site as CPCB primary` notice), `MonitoringMap` (violet community markers vs sky-blue CPCB mirrors, `16 Physical Sites (28 Feeds)` legend counter, popup mirror disclosures), and `StationDetailModal` (accurate OpenAQ API v3 footer + mirror banner).

---

## 3. CPCB NAQI Isolation & Verification Results

- Verified `backend/app/api/v1/overview.py` strictly filters `source == "cpcb_datagov"` across station counts, cycle timestamps, and pollutant averages. CPCB NAQI methodology and calculations remain untouched.
- Live `GET /api/v1/overview/summary`: `citywide_aqi = 90` (`Satisfactory`), `dominant_pollutant = "PM10"`, `measurement_semantics = "cpcb_subindex"`, `active_stations_count = 12`, `supplementary_openaq_stations_count = 16`.

| Verification Check | Result | Observed Outcome |
| --- | --- | --- |
| Backend Test Suite (`pytest tests/ -v`) | Passed | `226 passed, 0 failed` (`1.69s`) — includes new regression tests for CO `ppb` anomaly warning, missing units, Bellandur sensor lag masking, Jigani per-sensor staleness, co-located mirror detection, and `overview` CPCB source isolation |
| Frontend Lint (`npx oxlint .`) | Passed | `0 errors` (`10` pre-existing `react(set-state-in-effect)` warnings) |
| Frontend Build (`tsc -b && vite build`) | Passed | Built cleanly in `415ms` |
| Live API Verification (`/overview/summary`, `/stations`, `/stations?source=openaq`) | Passed | `total=28`, `cpcb_count=12`, `openaq_count=16`, `openaq_reference_mirror_count=14`, `openaq_overlaps_primary_count=12`, `openaq_community_count=2`, `distinct_physical_stations_count=16`; BTM Layout CO `1.14 ppb` preserved with `unit_warning`; Jigani SO2 `outdated` (`1047.72h`); Bellandur PM2.5 `outdated` (`8664.47h`) |
| Headless Chrome Playwright UI QA | Passed | `0` console errors, `0` page errors; verified `16 Physical Sites (28 Feeds)` legend, `2 community, 14 CPCB mirrors` breakdown, `AirGradient Community` filter showing `COMMUNITY MONITOR` + `OUTDATED PM2.5`, `OpenAQ (Physical)` showing `CPCB MIRROR`, `Same physical site as CPCB primary` + `CO UNIT CHECK`, and `StationDetailModal` showing `CPCB MIRROR (CO-LOCATED)`, per-sensor `STALE (13.24h)` tags, and `Unit Notice:` on CO |
