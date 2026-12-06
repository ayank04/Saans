# SAANS — Component, Visualization & Endpoint Audit Checklist

Status Legend: **PASS** | **FAIL** | **PARTIAL** | **NOT VERIFIED**

---

## Page 1: Overview Dashboard

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Summary Cards (`Citywide CPCB NAQI`, `PM2.5`, `PM10`, `Station Coverage`, `Dominant Pollutant`) | **PASS** | Renders `citywide_aqi = 92` (post-sync, `Satisfactory`, `PM10`, `aqi_subindex`), `8/12` CPCB reporting, and `2 community, 14 CPCB mirrors` breakdown cleanly. |
| CPCB vs OpenAQ Isolation in Overview AQI | **PASS** | Verified in `overview.py` (`source == "cpcb_datagov"`) + `test_overview_summary_openaq_isolation_filters_cpcb_source_only`. |
| `AqiTrendChart` (`24h` / `7d` / etc.) | **PASS** | Renders empty-state message when `24h` CPCB rows are absent (pre-sync), and renders `520×270` Chart.js canvas cleanly once live `24h` data synced. |
| `PollutantComparisonChart` | **PASS** | Renders `520×277` Chart.js canvas comparing sub-indices on `0–500` scale. |
| `MonitoringMap` & `ForecastChart` on Overview | **PASS** | Map renders `16 Physical Sites (28 Feeds)` (`15` tiles, `0` broken); `ForecastChart` renders `1095×260` canvas. |
| `IntelligencePanel` & Weather Strip | **PASS** | Displays rule-based factors and Open-Meteo `modelled_meteorology` (`27.0°C`, `35%`, `10.0 km/h`, `1090 m` BLH). |
| `Sync Now` Button & Live Refresh | **PASS** | Clicking `Sync Now` triggered `POST /api/v1/ingestion/trigger`, ingested `45` live CPCB records, and updated header to `Obs: 6 Dec 2026, 11:00 am IST` (`LIVE • FRESH`). |
| `AppHeader` Timestamp & Provenance Modal | **PASS** | IST formatting verified; modal discloses `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`, OpenAQ mirror vs community split, and Open-Meteo modelled classification. |

---

## Page 2: Air Quality Map (`MapExplorerPage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Station List & Coordinate Validation | **PASS** | `28` active feeds (`16` distinct physical locations); valid WGS84 Bengaluru coordinates (`12.78–13.03°N`, `77.49–77.70°E`). |
| Source Filters (`All Sources`, `CPCB (Sub-Index)`, `OpenAQ (Physical)`, `AirGradient Community`) | **PASS** | Tested all filter buttons in Playwright; counts & cards update accurately. |
| Reference Mirror vs Community Monitor Distinction | **PASS** | Cards, map markers (sky-blue vs violet), popups, and modals clearly distinguish `CPCB MIRROR` (`Same physical site as CPCB primary`) from `COMMUNITY MONITOR` (`AirGradient`). |
| Stale Sensor & CO Unit Warning Indicators | **PASS** | `OUTDATED PM2.5`, `STALE (13.24h)`, and `CO UNIT CHECK` / `Unit Notice:` render visibly on station cards, popups, and `StationDetailModal`. |
| Pollutant Chips & Sort Selector | **PASS** | Verified pollutant-level filtering and sorting (`aqi-desc`, `aqi-asc`, `name`). |
| Leaflet Map Tiles & `StationDetailModal` | **PASS** | `25` map tiles loaded (`0` broken); `Inspect Full Sensor Audit` opens modal cleanly with per-sensor timestamps in IST and native units (`µg/m³`, `ppb`, `Sub-Index`). |

---

## Page 3: Ward Intelligence (`WardIntelligencePage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Geodesic Coverage & `3 km` Station Buffers | **PASS** | Renders `12` CPCB stations (`mean_nearest_neighbor_km = 3.44 km`) and underserved coverage gap zones via Leaflet. |
| Search Filter (`Filter station or Bengaluru zone...`) | **PASS** | Tested `Silk Board` filter cleanly in Playwright. |
| Honest Boundary & Kriging Disclosures | **PASS** | Prominently shows `BBMP Ward Polygons: Not Loaded (0)` and `KRIGING: NOT IMPLEMENTED` plus `Spatial Coverage Limitation:` banner. |
| Official BBMP Ward Boundary / Kriging Predictions | **PARTIAL** | Feature tables (`wards`, `spatial_grid`, `kriging_predictions`) have `0` rows and are intentionally unimplemented; disclosed accurately instead of mocked. |

---

## Page 4: Forecasts (`ForecastsPage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Horizon Controls (`24h`, `48h`, `72h`, `120h`) | **PASS** | Tested all 4 horizon buttons (`GET /api/v1/forecasts/hourly?hours=24|48|72|120`) in Playwright with HTTP `200` and `0` errors. |
| Parameter Switches (`Modelled AQI`, `PM2.5`, `PM10`, `NO2`) | **PASS** | Chart switches cleanly between modelled NAQI (`Index`) and physical concentrations (`µg/m³`); CPCB measured overlay shown only on `Modelled AQI`. |
| Timezone & `120h` Trailing Null Handling | **PASS** | All timestamps formatted in `IST`; trailing slots past `2026-12-10T12:00Z` where CAMS AQ stops render `--` / `Unavailable` cleanly. |
| Source & No-ML Attribution | **PASS** | `MODELLED ESTIMATE (NO ML CORRECTION)` and `ECMWF / CAMS via Open-Meteo` clearly displayed (`is_ml_corrected: false`). |

---

## Page 5: Why Is The Air Bad? (`WhyIsTheAirBadPage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Ventilation Coefficient & Meteorological Context | **PASS** | Displays derived `3,027.8 m²/s` (`wind speed × BLH`) and 6 Open-Meteo `MODELLED METEOROLOGY` cards (`temp`, `RH`, `wind`, `direction`, `BLH`, `pressure`). |
| PM2.5 / PM10 Ratio & Sub-Index Inversion Disclosure | **PASS** | Displays `0.47` marked `(Derived)` + `inverted from CPCB sub-indices`. |
| Rule-Based Factors (`IntelligencePanel`) | **PASS** | Factors explicitly cite rule thresholds and measured/modelled provenance; zero unsupported ML source attribution. |
| Cross-Source Stale Baseline Notice | **PASS** | Fixed missing prominent banner; displays `Data Freshness Notice:` when `analysis.is_stale === true`. |

---

## Page 6: Health Advisories (`HealthAlertsPage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| NAQI Category, General Advisory & Group Advisories | **PASS** | Reflects live `Satisfactory` NAQI (`90` pre-sync / `92` post-sync), risk level, and sensitive group guidance. |
| Stale Observation Warning Banner | **PASS** | Prominent amber `Data Freshness Notice:` shown whenever CPCB baseline exceeds freshness threshold (`110.16 hours old` pre-sync). |
| Diurnal Activity Windows & Pollutant Warnings | **PASS** | Uses actual CPCB sub-indices (`aqi_subindex`) and observation timestamp (`IST`). |

---

## Page 7: Clean Routes (`CleanRoutesPage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Origin / Destination Selectors & `Compare Corridors` | **PASS** | Tested `Jayanagar -> Whitefield` switch and comparison recalculation in Playwright. |
| Direct vs Alternate Corridor Cards & Distance | **PASS** | Renders approximate geodesic distances, estimated durations, and CPCB stations within `4.5 km` (`mean_nearby_aqi`, `mean_nearby_pm25`). |
| Corridor Leaflet Map & Station Markers | **PASS** | Fixed OpenAQ marker overlap bug; map now plots strictly `2` polylines + `12` CPCB markers (`14` interactive paths). |
| MVP Methodology & Limitation Disclosure | **PASS** | `ESTIMATED CORRIDOR COMPARISON` badge and `Methodology & Data Limitations:` banner explicitly warn it is not personal exposure routing. |

---

## Page 8: Citizen Reports (`CitizenReportsPage`)

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Form Validation (`< 5` char description) | **PASS** | Rejected `"abc"` with visible `"at least 5 characters"` error. |
| Report Submission (`POST /api/v1/reports`) & Reload Persistence | **PASS** | Submitted `[QA-AUDIT-2026-12-06]` report, verified `"persisted to PostGIS (status: pending)"`, reloaded page, confirmed retrieval (`GET`), and cleaned test row afterwards. |
| Unverified Provenance & Photo Upload Disclosure | **PASS** | Displays `status='pending'` unverified notice and `"Photo upload storage is not configured"` disclaimer. |
| Leaflet Report Map & Category Filters | **PASS** | Map renders cleanly (`15` tiles loaded); category filter buttons work. |

---

## Cross-Cutting Infrastructure, Scheduler & Deployment

| Component / Check | Status | Evidence / Notes |
| --- | --- | --- |
| Responsive Desktop (`1440×900`) & Mobile (`390×844`) Layout | **PASS** | `0px` horizontal overflow (`scrollWidth === clientWidth`) across all `8` routes on both viewports; mobile drawer nav tested across all routes. |
| Console / JS Errors & Network Failures | **PASS** | `0` console errors, `0` uncaught JS exceptions, `0` broken images/tiles, `0` API `>=400` failures. |
| Backend Test Suite (`pytest tests/ -v`) | **PASS** | `226 passed, 0 failed` (`1.74s`). |
| Frontend Lint (`oxlint`) & Production Build (`vite build`) | **PASS** | `0` lint errors (`10` existing `react(set-state-in-effect)` warnings); production bundle built in `431ms`. |
| Periodic Background Scheduler Runtime | **FAIL / INACTIVE LOCALLY** | `ENABLE_EMBEDDED_SCHEDULER=False` locally; periodic loop was not running (`task-1876.log`), and `/api/v1/ingestion/status` reports `scheduler.enabled = true` from `CPCB_SCHEDULER_ENABLED` despite inactive loop. Manual sync works cleanly. |
| Cloud Production Deployment (`saans-api.onrender.com` / Vercel) | **FAIL** | `https://saans-api.onrender.com` returns `404` on all SAANS `/api/v1/*` routes (serves unrelated `/api/health` Phase-8 schema); `render.yaml` omits `OPENAQ_API_KEY`; latest code & migrations are uncommitted locally; no Vercel SAANS frontend exists. |
