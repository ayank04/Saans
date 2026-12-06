# SAANS — Data Freshness & Source Integrity Report

**Audit Reference Time (UTC):** `2026-12-06T06:44:00Z` (`2026-12-06 12:14 IST`)  
**Audit Freshness Thresholds (SAANS Audit Standard, Not Official CPCB/OpenAQ Criteria):**
- **Fresh:** `0 – 3 hours`
- **Delayed:** `> 3 – 24 hours`
- **Stale:** `> 24 – 72 hours`
- **Outdated:** `> 72 hours`

---

## 1. Source-Wise Freshness Overview

| Source | Provider / Mechanism | Pre-Audit DB State | Live External API Status | Post-Manual-Sync DB State | Semantics & Units |
| --- | --- | --- | --- | --- | --- |
| **CPCB / data.gov.in** | Resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` | **Outdated** (`110.15h`; last Run `#91` at `2026-12-01T17:20:41Z`; embedded scheduler disabled locally) | **Operational** (`723ms` with `User-Agent`; `56` records across `8/12` stations at `06-12-2026 11:00:00 IST` / `05:30:00Z`) | **Fresh** (`1.24h` for `8` reporting stations; `45` records inserted in Run `#98` at `06:43:25Z`; `4` unreporting stations remain `Outdated`) | `cpcb_subindex` (`0–500` integer sub-index scale, unit: `aqi_subindex`) |
| **Open-Meteo Weather** | `api.open-meteo.com/v1/forecast` | **Fresh** (`2026-12-06T06:00:00Z`, ingested `06:09:56Z`) | **Operational** (HTTP `200`, `2026-12-06T06:30:00Z`) | **Fresh** (`2026-12-06T06:30:00Z`, ingested `06:38:55Z`, `< 0.25h` old) | `modelled_meteorology` (`°C`, `%`, `hPa`, `km/h`, `°`, `mm`, `m` BLH) |
| **Open-Meteo CAMS AQ** | `air-quality-api.open-meteo.com/v1/air-quality` | **Current Run** (`reference_time = 2026-12-06T06:00:00Z`, ingested `06:10:01Z`, `3,900` rows) | **Operational** (HTTP `200`, `144` hourly points `2026-12-05T00:00 .. 2026-12-10T23:00Z`) | **Current Run** (`reference_time = 2026-12-06T06:00:00Z`, pollutants valid through `2026-12-10T12:00:00Z`) | `modelled_concentration` (`µg/m³` PM/NO2/SO2/O3, `mg/m³` CO; future horizons not age-classified) |
| **OpenAQ v3** | `api.openaq.org/v3` (`16` active Bengaluru locations within 60d) | **Mixed (`Fresh` to `Outdated`)** (ingested `06:09:06Z` in Run `#94`; `82` rows inserted, `0` on repeats `#95–#97`) | **Operational** (HTTP `200` via `X-API-Key`; `10` older/unreporting sites excluded) | **Mixed (`Fresh` to `Outdated`)** (`1.60h` Koramangala PM2.5 to `8,664.60h` Bellandur PM2.5) | `openaq_concentration` (`µg/m³`, `ppb`; excluded from CPCB citywide AQI) |

---

## 2. Ingestion Failures & Operational Observations

- **Root Cause of Pre-Audit CPCB Staleness:** `ENABLE_EMBEDDED_SCHEDULER` defaults to `False` in `backend/app/core/config.py` and was unset in root `.env`. Consequently, no periodic scheduler executed between Run `#91` (`2026-12-01T17:20:41Z`) and manual `Sync Now` Run `#98` (`2026-12-06T06:43:23Z`).
- **Historical Interrupted Runs (`ingestion_runs`):** Runs `#85`, `#87`, `#88`, `#89` (`2026-11-29` – `2026-12-01`) failed cleanly with `"Interrupted before completion (marked stale)."` and Run `#78` (`2026-10-17`) failed with `"Exhausted 3 fetch attempts"` due to upstream connection errors. Subsequent runs `#90`, `#91`, `#94–#98` completed with `0` duplicate DB rows.
- **`api.data.gov.in` User-Agent Sensitivity:** Direct requests without `User-Agent` hit `45s` `ReadTimeout`, whereas `CPCBDataGovFetcher` (`User-Agent: SAANS-Platform/1.0`) returned `56` records in `723ms`.

---

## 3. Station-Wise & Pollutant-Wise Freshness Table

### 3A. CPCB / data.gov.in (`source = cpcb_datagov`, Semantics: `cpcb_subindex`, Unit: `aqi_subindex`)

*(Comparing live source timestamp `06-12-2026 11:00:00 IST = 2026-12-06T05:30:00Z` vs SAANS post-sync DB; ingestion status: `Completed` via Run `#98` at `06:43:25Z` for active sensors.)*

| Station | Pollutant | Latest Source Timestamp (UTC) | Latest DB Timestamp (UTC) | DB Age | Ingestion Status | Freshness |
| --- | --- | --- | --- | --- | --- | --- |
| **BTM Layout, Bengaluru - CPCB** | `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, `NH3` (all 7) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **Bapuji Nagar, Bengaluru - KSPCB** | `CO`, `NH3`, `NO2`, `O3`, `SO2` (5 params) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **Bapuji Nagar, Bengaluru - KSPCB** | `PM2.5`, `PM10` | `2026-12-06T05:30:00Z` (`NA` upstream) | `2026-11-29T08:30:00Z` | `166.24h` | Skipped (`NA`) | **Outdated** |
| **City Railway Station, Bengaluru - KSPCB** | `CO`, `NO2`, `PM10` (3 params) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **City Railway Station, Bengaluru - KSPCB** | `PM2.5`, `SO2`, `O3`, `NH3` | `2026-12-06T05:30:00Z` (`NA` upstream) | `2026-11-29` / N/A | — | Skipped (`NA`) | **Unavailable / NA** |
| **Hebbal, Bengaluru - KSPCB** | `CO`, `O3`, `PM10`, `PM2.5`, `SO2` (5 params) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **Hebbal, Bengaluru - KSPCB** | `NH3`, `NO2` | `2026-12-06T05:30:00Z` (`NA` upstream) | `2026-12-01T16:30:00Z` | `110.24h` | Skipped (`NA`) | **Outdated** |
| **Jayanagar 5th Block, Bengaluru - KSPCB** | `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, `NH3` (all 7) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **RVCE-Mailasandra, Bengaluru - KSPCB** | `CO`, `NH3`, `NO2`, `O3`, `SO2` (5 params) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **RVCE-Mailasandra, Bengaluru - KSPCB** | `PM2.5`, `PM10` | `2026-12-06T05:30:00Z` (`NA` upstream) | *(No recent valid PM)* | — | Skipped (`NA`) | **Unavailable / NA** |
| **Shivapura_Peenya, Bengaluru - KSPCB** | `CO`, `NH3`, `NO2`, `O3`, `PM10`, `PM2.5` (6 params) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **Shivapura_Peenya, Bengaluru - KSPCB** | `SO2` | `2026-12-06T05:30:00Z` (`NA` upstream) | `2026-12-01T16:30:00Z` | `110.24h` | Skipped (`NA`) | **Outdated** |
| **Silk Board, Bengaluru - KSPCB** | `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, `NH3` (all 7) | `2026-12-06T05:30:00Z` | `2026-12-06T05:30:00Z` | `1.24h` | Success (`#98`) | **Fresh** |
| **Peenya, Bengaluru - CPCB** | All 7 (`CO, NH3, NO2, O3, PM10, PM2.5, SO2`) | *(Not returned by API)* | `2026-12-01T16:30:00Z` | `110.24h` | Absent upstream | **Outdated** |
| **Sanegurava Halli, Bengaluru - KSPCB** | `CO`, `NO2`, `PM10`, `SO2` | *(Not returned by API)* | `2026-12-01T16:30:00Z` | `110.24h` | Absent upstream | **Outdated** |
| **Hombegowda Nagar, Bengaluru - KSPCB** | All 7 pollutants | *(Not returned by API)* | `2026-10-15`..`2026-10-18` | `1176–1236h` | Absent upstream | **Outdated** |
| **Kasturi Nagar, Bengaluru - KSPCB** | All 7 pollutants | *(Not returned by API)* | `2026-10-18T06:30:00Z` | `1176.24h` | Absent upstream | **Outdated** |

*(Pre-sync baseline at audit start had all 12 CPCB stations `Outdated` at `110.15h`–`1236.15h`.)*

---

### 3B. Open-Meteo Forecasts & Meteorology (`modelled_concentration` / `modelled_meteorology`)

| Dataset | Generation / Reference Time (UTC) | Validity Period / Observation Timestamp (UTC) | DB Table & Count | Status | Units & Semantics |
| --- | --- | --- | --- | --- | --- |
| **Weather Current** | Live model analysis `2026-12-06T06:30:00Z` | `2026-12-06T06:30:00Z` (Age `~0.24h`) | `weather_observations` (`6` rows; latest ingested `06:38:55Z`) | **Fresh** | `modelled_meteorology` (`°C`, `%`, `hPa`, `km/h`, `°`, `mm`, `m` BLH) |
| **CAMS Hourly Forecast (24h–120h)** | `reference_time = 2026-12-06T06:00:00Z` | Pollutants valid `2026-12-06T06:00Z .. 2026-12-10T12:00Z` (`102h` ahead); Weather grid to `2026-12-10T23:00Z` | `cams_forecast_data` (`3,900` rows; latest ingested `06:10:01Z`) | **Current Model Run** *(Future horizons not age-classified)* | `modelled_concentration` (`µg/m³` PM2.5/PM10/NO2/SO2/O3, `mg/m³` CO; trailing null AQ slots omitted safely) |

---

### 3C. OpenAQ v3 (`source = openaq`, Semantics: `openaq_concentration`, Excluded from CPCB AQI)

*(Per-sensor freshness audited strictly using individual pollutant sensor timestamps — never location `datetimeLast` or auxiliary sensors. Ingestion Runs `#94–#97` completed with `82` supported rows persisted, `88` unsupported parameters excluded, `0` duplicates on re-runs.)*

| Station (OpenAQ ID & Role) | Pollutant(s) | Latest Source Sensor Timestamp (UTC) | Latest DB Timestamp (UTC) | Age | Freshness | Unit & Warnings |
| --- | --- | --- | --- | --- | --- | --- |
| **Koramangala** (`openaq_6206921`, **AirGradient Community**) | `PM2.5` (`#15203555`) | `2026-12-06T06:00:00Z` *(live ticked during audit)* | `2026-12-06T05:00:00Z` | `1.60h` | **Fresh** | `µg/m³`; owner `"Bangalore - Koramangala Indoor"` flagged (`indoor_owner_flagged`) |
| **Bellandur** (`openaq_6146655`, **AirGradient Community**) | `PM2.5` (`#14754075`) | `2025-12-10T06:00:00Z` *(locLast `2026-12-06T06:00Z` from RH/temp/um003)* | `2025-12-10T06:00:00Z` | `8,664.60h` | **Outdated** | `µg/m³`; location-vs-sensor lag flagged |
| **BTM Layout** (`openaq_5548`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, O3` (`µg/m³`); `NO2, SO2, CO` (`ppb`) | `2026-12-05T17:15:00Z` | `2026-12-05T17:15:00Z` | `13.35h` | **Delayed** | `CO = 1.14 ppb` flagged (`unit_warning`) |
| **City Railway Station** (`openaq_5574`, **CPCB Mirror — Co-located**) | `PM10` (`µg/m³`); `NO2, SO2, CO` (`ppb`) | `2026-12-05T17:00:00Z` | `2026-12-05T17:00:00Z` | `13.60h` | **Delayed** | `CO = 2.02 ppb` flagged (`unit_warning`) |
| **Jayanagar 5th Block** (`openaq_6973`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, O3` (`µg/m³`); `NO2, SO2, CO` (`ppb`) | `2026-12-05T17:15:00Z` | `2026-12-05T17:15:00Z` | `13.35h` | **Delayed** | `CO = 0.49 ppb` flagged (`unit_warning`) |
| **Silk Board** (`openaq_6975`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, O3` (`µg/m³`); `NO2, SO2, CO` (`ppb`) | `2026-12-05T17:30:00Z` | `2026-12-05T17:30:00Z` | `13.11h` | **Delayed** | `CO = 0.77 ppb` flagged (`unit_warning`) |
| **RVCE-Mailasandra** (`openaq_3409385`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, O3` (`µg/m³`); `NO2, SO2, CO` (`ppb`) | `2026-12-05T17:15:00Z` | `2026-12-05T17:15:00Z` | `13.36h` | **Delayed** | `CO = 2.39 ppb` flagged (`unit_warning`) |
| **Bapuji Nagar** (`openaq_6974`, **CPCB Mirror — Co-located**) | `NO2, SO2, CO, O3` | `2026-12-05T17:15:00Z` | `2026-12-05T17:15:00Z` | `13.35h` | **Delayed** | `CO = 0.16 ppb` flagged (`unit_warning`) |
| **Bapuji Nagar** (`openaq_6974`, **CPCB Mirror — Co-located**) | `PM2.5`, `PM10` | `2026-12-05T14:00:00Z` | `2026-12-05T14:00:00Z` | `16.60h` | **Delayed** | Lags 3.25h behind gas sensors |
| **Hebbal** (`openaq_6984`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, SO2, CO, O3` | `2026-12-05T17:15:00Z` | `2026-12-05T17:15:00Z` | `13.35h` | **Delayed** | `CO = 0.73 ppb` flagged (`unit_warning`) |
| **Hebbal** (`openaq_6984`, **CPCB Mirror — Co-located**) | `NO2` (`#12235246`) | `2026-12-04T05:30:00Z` | `2026-12-04T05:30:00Z` | `49.10h` | **Stale** | Per-sensor lag >24h flagged |
| **Shivapura_Peenya** (`openaq_3409393`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, NO2, CO, O3` | `2026-12-05T17:30:00Z` | `2026-12-05T17:30:00Z` | `13.11h` | **Delayed** | `CO = 1.23 ppb` flagged (`unit_warning`) |
| **Shivapura_Peenya** (`openaq_3409393`, **CPCB Mirror — Co-located**) | `SO2` (`#12237647`) | `2026-12-03T13:15:00Z` | `2026-12-03T13:15:00Z` | `65.36h` | **Stale** | Per-sensor lag >24h flagged |
| **Jigani** (`openaq_3409434`, **CPCB via OpenAQ — Not in active primary**) | `PM2.5, PM10, NO2, CO, O3` | `2026-12-05T06:15:00Z` | `2026-12-05T06:15:00Z` | `24.35h` | **Stale** | `CO = 0.55 ppb` flagged (`unit_warning`) |
| **Jigani** (`openaq_3409434`, **CPCB via OpenAQ**) | `SO2` (`#12243010`) | `2026-10-23T14:45:00Z` | `2026-10-23T14:45:00Z` | `1,047.85h` | **Outdated** | `Per-sensor staleness` warning (>43d lag) |
| **Peenya** (`openaq_5607`, **CPCB Mirror — Co-located**) | `PM2.5, NO2, SO2, CO, O3` | `2026-12-04T15:30:00Z` | `2026-12-04T15:30:00Z` | `39.10h` | **Stale** | `CO = 0.64 ppb` flagged (`unit_warning`) |
| **Peenya** (`openaq_5607`, **CPCB Mirror — Co-located**) | `PM10` (`#12235369`) | `2026-12-02T06:15:00Z` | `2026-12-02T06:15:00Z` | `96.35h` | **Outdated** | Per-sensor lag >24h flagged |
| **Sanegurava Halli** (`openaq_5644`, **CPCB Mirror — Co-located**) | `PM10, NO2, SO2, CO` | `2026-12-03T08:30:00Z` | `2026-12-03T08:30:00Z` | `70.11h` | **Stale** | `CO = 0.33 ppb` flagged (`unit_warning`) |
| **Hombegowda Nagar** (`openaq_6983`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, NO2, SO2, CO, O3` | `2026-11-26T12:30:00Z` | `2026-11-26T12:30:00Z` | `234.10h` | **Outdated** | `CO = 0.76 ppb` flagged (`unit_warning`) |
| **Kasturi Nagar** (`openaq_3409388`, **CPCB Mirror — Co-located**) | `PM2.5, PM10, NO2, SO2, CO, O3` | `2026-11-20T21:00:00Z` | `2026-11-20T21:00:00Z` | `369.60h` | **Outdated** | `CO = 1.01 ppb` flagged (`unit_warning`) |
| **BWSSB Kadabesanahalli** (`openaq_3409312`, **CPCB via OpenAQ — Not in active primary**) | `PM2.5, PM10, SO2, CO` (`10:30Z`), `O3` (`06:00Z`), `NO2` (`03:15Z`) | `2026-10-11T03:15Z–10:30Z` | `2026-10-11T03:15Z–10:30Z` | `1,340–1,347h` | **Outdated** | `CO = 0.94 ppb` flagged (`unit_warning`) |

*(Also excluded upstream before `/latest` fetch: 10 older/inactive OpenAQ Bengaluru sites including 2018 sites `412,594,797,2589,2592`, 2022 site `5547`, never-reported `229473`, 2025 site `2498781`, and Apr/Aug 2026 AirGradient sites `6119271` and `6514356`.)*
