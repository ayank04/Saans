# SAANS — CPCB Source Data Semantics Investigation Report

**Investigation Date:** 2 December 2026, 02:17 IST  
**Target Resource:** `data.gov.in` Resource ID `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` (*"Real time Air Quality Index from various locations"*, Catalog UUID `a3e7afc6-b799-4ede-b143-8e074b27e062`)  
**Scope:** Read-only forensic verification. **No production code, AQI logic, database records, or migrations were modified.**

---

## Executive Conclusion

**Authoritative evidence proves with HIGH confidence that `data.gov.in` resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` does NOT publish raw ambient pollutant concentrations ($\mu\text{g/m}^3$ / $\text{mg/m}^3$).**  
Instead, `min_value`, `max_value`, and `avg_value` in this resource represent **pre-computed CPCB AQI Sub-Index values (0–500 integer scale)**—confirmed conclusively against live CPCB portal values and official CPCB daily AQI bulletins for `PM2.5`, `PM10`, and `CO`, and strongly supported across `NO2`, `SO2`, `O3`, and `NH3` by homogeneous schema design and `100%` integer record distributions (`1,921 / 1,921` DB rows).

Consequently, SAANS's current pipeline—which treats `PM2.5`, `PM10`, `NO2`, `SO2`, `O3`, and `NH3` `avg_value` numbers as raw concentrations while only inverting `CO > 10.0`—is **double-indexing `PM2.5` and `PM10`**, inflating citywide AQI (`133 Moderate` instead of CPCB's `~89–92 Satisfactory`) and reversing the dominant pollutant (`PM2.5` instead of `PM10`).

---

## 1. Phase 1 — Raw API Investigation & Metadata Evidence

### 1.1 Exact `data.gov.in` Schema Metadata (Captured Live `2026-12-01T20:05Z`)
A direct HTTP GET (`200 OK`, `3.65s`, `63` Bengaluru records; `1.08s`, `20` India sample records) to `https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` returned the following top-level envelope metadata (stripped by `CPCBDataGovFetcher.fetch()`, which returns only `data.get("records", [])`):

- **`title` / `desc`:** `"Real time Air Quality Index from various locations"`
- **`org`:** `["Ministry of Environment, Forest and Climate Change", "Central Pollution Control Board"]`
- **`target_bucket`:** `{"index": "air_quality", "type": "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"}`
- **`field` array (11 columns total):**
  ```json
  [
    {"name": "country", "id": "country", "type": "keyword"},
    {"name": "state", "id": "state", "type": "keyword"},
    {"name": "city", "id": "city", "type": "keyword"},
    {"name": "station", "id": "station", "type": "keyword"},
    {"name": "last_update", "id": "last_update", "type": "keyword"},
    {"name": "latitude", "id": "latitude", "type": "keyword"},
    {"name": "longitude", "id": "longitude", "type": "keyword"},
    {"name": "pollutant_id", "id": "pollutant_id", "type": "keyword"},
    {"name": "pollutant_min", "id": "min_value", "type": "keyword"},
    {"name": "pollutant_max", "id": "max_value", "type": "keyword"},
    {"name": "pollutant_avg", "id": "avg_value", "type": "keyword"}
  ]
  ```
- **Critical Finding:** There is **no `pollutant_unit` field** anywhere in the API payload or schema, and all numeric values are serialized as strings (`"type": "keyword"`). Similarly, inspecting the public OGD catalog webpage (`https://data.gov.in/resource/real-time-air-quality-index-various-locations`) confirmed zero occurrences of `"microgram"`, `"milligram"`, `"unit"` (field-level), `"sub-index"`, or `"concentration"` in `catalogData.body` (`"Get Real time National Air Quality Index values from different monitoring stations across India..."`).

### 1.2 Untouched Raw API Example Records (`last_update: "02-12-2026 01:00:00"` IST)

**Bengaluru Samples (`filters[state]=Karnataka&filters[city]=Bengaluru`):**
```json
[
  {
    "country": "India", "state": "Karnataka", "city": "Bengaluru",
    "station": "RVCE-Mailasandra, Bengaluru - KSPCB",
    "last_update": "02-12-2026 01:00:00",
    "latitude": "12.921418", "longitude": "77.502466",
    "pollutant_id": "CO", "min_value": "100", "max_value": "104", "avg_value": "102"
  },
  {
    "country": "India", "state": "Karnataka", "city": "Bengaluru",
    "station": "Peenya, Bengaluru - CPCB",
    "last_update": "02-12-2026 01:00:00",
    "latitude": "13.0270199", "longitude": "77.494094",
    "pollutant_id": "PM2.5", "min_value": "50", "max_value": "78", "avg_value": "68"
  },
  {
    "country": "India", "state": "Karnataka", "city": "Bengaluru",
    "station": "Bapuji Nagar, Bengaluru - KSPCB",
    "last_update": "02-12-2026 01:00:00",
    "latitude": "12.951913", "longitude": "77.539784",
    "pollutant_id": "CO", "min_value": "6", "max_value": "45", "avg_value": "26"
  },
  {
    "country": "India", "state": "Karnataka", "city": "Bengaluru",
    "station": "Silk Board, Bengaluru - KSPCB",
    "last_update": "02-12-2026 01:00:00",
    "latitude": "12.917348", "longitude": "77.622813",
    "pollutant_id": "PM2.5", "min_value": "37", "max_value": "148", "avg_value": "71"
  },
  {
    "country": "India", "state": "Karnataka", "city": "Bengaluru",
    "station": "Silk Board, Bengaluru - KSPCB",
    "last_update": "02-12-2026 01:00:00",
    "latitude": "12.917348", "longitude": "77.622813",
    "pollutant_id": "PM10", "min_value": "63", "max_value": "122", "avg_value": "90"
  }
]
```

**All-India Sample Records (Key Proof Cases, `02-12-2026 01:00:00` IST):**
```json
[
  {
    "state": "Bihar", "city": "Hajipur",
    "station": "Industrial Area, Hajipur - BSPCB",
    "last_update": "02-12-2026 01:00:00",
    "pollutant_id": "PM2.5", "min_value": "62", "max_value": "309", "avg_value": "158"
  },
  {
    "state": "Bihar", "city": "Gopalganj",
    "station": "Samrat Ashok Nagar, Gopalganj-BSPCB",
    "last_update": "02-12-2026 01:00:00",
    "pollutant_id": "CO", "min_value": "116", "max_value": "125", "avg_value": "120"
  },
  {
    "state": "Bihar", "city": "Bihar Sharif",
    "station": "D M Colony, Bihar Sharif - BSPCB",
    "last_update": "02-12-2026 01:00:00",
    "pollutant_id": "CO", "min_value": "5", "max_value": "6", "avg_value": "6"
  }
]
```

---

## 2. Phase 2 — Authoritative CPCB Cross-Checks (`airquality.cpcb.gov.in` & CPCB Daily Bulletin)

We compared raw `data.gov.in` `3b01bcb8` records against **two authoritative official CPCB publications** captured during this session (plus independent AQICN CPCB-sourced Bengaluru telemetry):

1. **Official CPCB Daily AQI Bulletin PDF (`https://www.cpcb.gov.in/upload/Downloads/AQI_Bulletin_20261201.pdf` — *Air Quality Index on Dec 01, 2026 @ 4 PM*, past-24h average):**
   - **Bengaluru (Row 43):** Air Quality = **`Satisfactory`**, Index Value = **`92`**, Prominent Pollutant = **`PM10`**, Stations = **`7/14`**
   - **Hajipur (Row 114):** Air Quality = **`Moderate`**, Index Value = **`157`**, Prominent Pollutant = **`PM2.5`**, Stations = **`1/1`**
   - **Gopalganj (Row 106):** Air Quality = **`Moderate`**, Index Value = **`111`**, Prominent Pollutant = **`PM2.5`**, Stations = **`1/1`**
   - **Bihar Sharif (Row 55):** Air Quality = **`Moderate`**, Index Value = **`118`**, Prominent Pollutant = **`PM2.5`**, Stations = **`1/1`**
   - *(Note: On Page 16 of the bulletin, CPCB explicitly notes: `"In case of a city with multiple monitoring locations, average value is used to indicate air quality... For AQI of monitoring locations, website (http://cpcb.gov.in) may be referred."`)*

2. **Official CPCB Live Portal Ticker (`https://airquality.cpcb.gov.in/AQI_India/`, `Date & Time : 02Dec2026, 02:00 AM` IST):**
   - **`Bengaluru : 89`** (`Satisfactory`)
   - **`Hajipur : 158`** (`Moderate`, single `1/1` station)
   - **`Gopalganj : 130`** (`Moderate`, single `1/1` station)
   - **`Bihar Sharif : 123`** (`Moderate`, single `1/1` station)
   *(Station-level query dropdown on `airquality.cpcb.gov.in/ccr/all-india-aqi-portal` is CAPTCHA-gated (`Captcha * Verify`), so it was not bypassed.)*

### Decisive Quantitative Cross-Check Proofs

- **Proof 1 — Single-Station City `Hajipur` (`PM2.5`):**
  - `data.gov.in` (`02-12-2026 01:00:00` IST) reports `Industrial Area, Hajipur - BSPCB` (`Hajipur`'s only station, `1/1`) has **`PM2.5` `avg_value = "158"`** (`PM10 = 91`, `CO = 54`).
  - Official CPCB live portal (`02Dec2026, 02:00 AM`) reports **`Hajipur : 158`**, and the Dec 1 4 PM CPCB Bulletin reports **`Hajipur: 157 (Moderate), Prominent: PM2.5`**.
  - **Contradiction test:** If `"158"` were raw $\mu\text{g/m}^3$, CPCB's `PM2.5` breakpoint formula would yield AQI **`329 (Very Poor)`** (`300 + (158 - 120) × 100 / 130`). Matching official **`158`** proves **`PM2.5` `avg_value` in `3b01bcb8` IS ALREADY THE CPCB SUB-INDEX**.

- **Proof 2 — Multi-Station City `Bengaluru` (`PM10` vs `PM2.5`):**
  - Across the 7 PM10-reporting Bengaluru stations at `02-12-2026 01:00:00` IST (`BTM Layout: 140`, `Hebbal: 78`, `Jayanagar: 81`, `Peenya: 91`, `Sanegurava Halli: 59`, `Shivapura_Peenya: 86`, `Silk Board: 90`), arithmetic mean of `PM10 avg_value` = **`89.29` → `89`**. Across the 6 PM2.5-reporting stations (`64, 56, 83, 68, 42, 71`), mean `PM2.5 avg_value` = **`64.0`**.
  - Official CPCB portal (`02:00 AM` IST) reports **`Bengaluru : 89`**! Had `PM2.5` `avg_value` been $\mu\text{g/m}^3$, CPCB NAQI would be **`113 (Moderate, PM2.5)`**—not **`89 (Satisfactory, PM10)`**.
  - Likewise, in DB at `2026-12-01T16:30:00Z` (`22:00 IST`), `PM10` mean = **`89.86` (`90`)** and `PM2.5` mean = **`69.67` (`70`)** → true CPCB citywide AQI = **`90` (`Satisfactory`, Dominant: `PM10`)**, closely consistent with CPCB's 4 PM Bulletin (**`92 Satisfactory, PM10`**) and 2 AM live portal (**`89`**).

- **Proof 3 — Bengaluru Independent Cross-Check via AQICN (US EPA AQI, `Dec 1 2026 21:00 IST`, source: CPCB):**
  - **Jayanagar 5th Block:** AQICN reports US EPA PM2.5 AQI = `152` ($\approx 56\text{ }\mu\text{g/m}^3$). On the Indian CPCB scale, $56\text{ }\mu\text{g/m}^3$ yields sub-index **`93`**, aligning with DB `22:00 IST` `avg_value = 89` (`≈ 53.4 µg/m³`) rather than raw `89 µg/m³` (`CPCB 197`, `US EPA ~172`).
  - **Silk Board:** AQICN reports US EPA CO AQI = `5` ($\approx 0.5\text{ mg/m}^3$), NO2 AQI = `15` ($\approx 30\text{ }\mu\text{g/m}^3$), SO2 AQI = `4` ($\approx 7.3\text{ }\mu\text{g/m}^3$), O3 AQI = `19` ($\approx 40\text{ }\mu\text{g/m}^3$). Meanwhile `data.gov.in` reports `CO = 39–50` (CPCB sub-index `≈ 0.78–1.0 mg/m³`), `NO2 = 42` (CPCB sub-index `≈ 33.6 µg/m³`), `SO2 = 11` (CPCB sub-index `≈ 8.8 µg/m³`), `O3 = 37–46` (CPCB sub-index `= 37–46 µg/m³`).

- **Proof 4 — `CO` Sub-Indices Below `10` (`Bihar Sharif`):**
  - In `india_sample` (`02-12-2026 01:00:00` IST), `Bihar Sharif` (`1/1` station) reports `CO` `min=5, max=6, avg=6` alongside `NO2=9`, `SO2=7`, while Official CPCB AQI is `123` (driven by `PM2.5`).
  - This refutes SAANS's assumption that `data.gov.in` `CO <= 10.0` values are ambient `mg/m³`: an integer `6` in `data.gov.in` is sub-index `6` (`≈ 0.12 mg/m³`), NOT `6.0 mg/m³` (`sub-index 150 Moderate`).

---

## 3. Phase 3 — Cross-Pollutant Validation (All 7 Pollutants & DB Audit)

Checking all **1,921** `cpcb_datagov` rows stored in PostgreSQL (`2026-10-13` to `2026-12-01`): every single value (`1,921 / 1,921`) is an **exact integer** stored with inferred units (`mg/m³` for CO, `μg/m³` for others):

| Pollutant | DB Rows / Exact Ints | DB Range | Live `01:00 IST` Range | Confirmed Semantics | Confidence |
| :--- | :---: | :---: | :---: | :--- | :---: |
| **`PM2.5`** | 225 / 225 | `6 – 132` | `42 – 83` (BLR), `158` (Hajipur) | **CPCB AQI Sub-Index (0–500)** | **High (Proven)** |
| **`PM10`** | 264 / 264 | `25 – 166` | `59 – 140` (BLR), `54 – 118` (India) | **CPCB AQI Sub-Index (0–500)** *(equal to $\mu\text{g/m}^3$ in `0–100`, sub-index above `100`)* | **High (Proven)** |
| **`CO`** | 269 / 269 | `11 – 101` | `26 – 102` (BLR), `6 – 120` (India) | **CPCB AQI Sub-Index (0–500)** | **High (Proven)** |
| **`O3`** | 305 / 305 | `0 – 119` | `18 – 54` (BLR), `9 – 21` (India) | **CPCB AQI Sub-Index (0–500)** *(equal to $\mu\text{g/m}^3$ in `0–100`, sub-index above `100`)* | **Moderate-High** *(100% integers + uniform API pipeline; no O3-dominant live station captured)* |
| **`NO2`** | 270 / 270 | `7 – 42` | `22 – 42` (BLR), `8 – 26` (India) | **CPCB AQI Sub-Index (0–500)** *(Note: sub-index `0–50` maps to `0–40 µg/m³`)* | **Moderate-High** *(consistent with AQICN `NO2` + uniform schema; awaiting NO2-dominant `data.gov.in` match)* |
| **`SO2`** | 308 / 308 | `3 – 36` | `4 – 35` (BLR), `7 – 45` (India) | **CPCB AQI Sub-Index (0–500)** *(Note: sub-index `0–50` maps to `0–40 µg/m³`)* | **Moderate-High** *(consistent with AQICN `SO2` + uniform schema)* |
| **`NH3`** | 280 / 280 | `0 – 5` | `1 – 4` (BLR), `5` (Jamui) | **CPCB AQI Sub-Index (0–500)** *(Note: sub-index `1–5` maps to `4–20 µg/m³`)* | **Moderate-High** *(physical urban Bengaluru NH3 is typically `4–20 µg/m³`, matching sub-index `1–5` better than `1–5 µg/m³`, though direct NH3-dominant CPCB check is unavailable)* |

**Existing DB Storage Bug Confirmed:** `CPCBDataGovNormalizer` (lines 79–87 of `cpcb_datagov.py`) wrote **sub-index values** into `station_measurements.value` with hardcoded `unit = "mg/m³"` (CO) and `"μg/m³"` (all other pollutants) because `data.gov.in` omits unit metadata. Existing `CO` normalization in `overview.py` / `stations.py` (`> 10.0`) correctly identified CO as a sub-index, **but missed `CO <= 10.0` sub-indices (like Bihar Sharif `CO=6`) and left `PM2.5`–`NH3` mislabeled as concentrations and double-indexed.**

---

## 4. Phase 4 — Impact Assessment

| SAANS Subsystem | Status / Trustworthiness | Exact Impact | Confidence |
| :--- | :--- | :--- | :---: |
| **Citywide AQI `133` (`Overview`)** | **Untrustworthy (Overstated / Double-Indexed)** | Dec 1 `16:30Z` citywide `PM2.5 = 69.67` and `PM10 = 89.86` are sub-indices. Treating `PM2.5 = 69.67` as $\mu\text{g/m}^3$ inflates Bengaluru AQI from **`90` (`Satisfactory`, Dominant: `PM10`)** to **`133` (`Moderate`, Dominant: `PM2.5`)**, mismatching CPCB Bulletin (`92 Satisfactory, PM10`) and CPCB Portal (`89`). | **High** |
| **Station-Level AQI (`Map Explorer`, `Ward`, `Routes`)** | **Untrustworthy (Overstated)** | Stations like `Silk Board` (`PM2.5=95`, `PM10=94`) are inflated from true **`95 (Satisfactory)`** to **`217 (Poor)`** (`+122` pts); `Jayanagar 5th Block` (`89/82`) from **`89 (Satisfactory)`** to **`197 (Moderate)`** (`+108` pts). Any `CO` sub-index `<=10` risks false `150` spikes. | **High** |
| **Pollutant Comparison Chart (`PollutantComparisonChart.tsx`)** | **Distorted Units (`PM2.5`–`NH3`)** | Only `CO` (`0.82 mg/m³`, inverted from sub-index `41.12`) is in real concentration units. `PM2.5` (`69.67`) is plotted as `69.67 µg/m³` (`116% Exceeded`), whereas true `PM2.5` equivalent of sub-index `69.67` is **`~41.8 µg/m³` (`~70%`, Within CPCB 60 µg/m³ Limit)**. | **High** |
| **Historical Timeseries (`station_measurements`)** | **Valid Ordinal Trends, Mislabeled Concentration Units** | All `1,921` stored rows faithfully preserve CPCB's published sub-index numbers (`Oct 13 – Dec 1`), except `CO` timeseries inverts `>10` back to `mg/m³` while `PM2.5`–`NH3` display raw sub-indices mislabeled as `µg/m³`. | **High** |
| **Open-Meteo Forecasts (`cams_forecast_data`)** | **Forecast Series Clean; Comparison Overlay Affected** | Open-Meteo `1,440` rows (`18.7 µg/m³` PM2.5, `0.591 mg/m³` CO) are true physical concentrations (`calculate_overall_aqi(..., convert_cpcb_co_subindex=False)`), unaffected by `data.gov.in`. However, `ForecastChart`'s `"Current CPCB Measured Mean"` line (`133` / `69.67`) is inflated, and future ML bias correction would learn false residuals if trained against un-inverted CPCB sub-indices. | **High** |
| **Database Re-Ingestion Needed?** | **No (And Impossible Historically)** | `3b01bcb8` provides only the latest snapshot (no historical backfill API). Because raw `avg_value` integers were preserved verbatim in `station_measurements.value`, historical records do **not** need deletion or re-ingestion—only accurate scale classification (`cpcb_subindex`) and inversion (`sub_index_to_concentration`) at read/normalization time. | **High** |

---

## 5. Recommended Normalization & Architecture (Future Implementation Plan)

1. **Preserve Explicit Measurement Semantics in Ingestion & Schema:**
   - Tag `cpcb_datagov` records explicitly as **`source_scale = "cpcb_subindex"`** (and `unit = "aqi_subindex"`, **not** hardcoded `"mg/m³"`/`"μg/m³"`).
   - Keep `open_meteo` and `openaq` explicitly tagged as **`source_scale = "concentration"`** (`µg/m³` / `mg/m³`).
2. **Eliminate the `CO <= 10.0` Heuristic & Treat All 7 `cpcb_datagov` Sub-Indices Consistently:**
   - For `cpcb_datagov` (`source_scale = "cpcb_subindex"`), use `avg_value` **directly as the CPCB AQI sub-index** (including `CO = 6` or `CO = 102`—zero thresholding!) and compute station/city overall AQI strictly via `max(sub_indices)` (still enforcing `>= 3` pollutants and `PM2.5` or `PM10` present).
   - To display concentration estimates in `µg/m³` / `mg/m³` (for `PollutantComparisonChart`, NAAQS compliance percentages, and ML training against Open-Meteo), invert each sub-index back to **estimated concentration equivalent** via `sub_index_to_concentration(code, sub_index)` and clearly annotate it as **`Derived from CPCB sub-index`**.
3. **Never Alter Legacy Data Destructively:**
   - Apply a forward-safe metadata column or read-layer `source == "cpcb_datagov"` mapping for historical `station_measurements` (`1,921` rows) so all Oct–Dec history remains intact and gains accurate units and AQI values (`90 Satisfactory` instead of `133 Moderate` on Dec 1).
4. **Optional Verification When Upstream `data.gov.in` Stabilizes:**
   - During daytime API stability, perform one additional spot check on a `NO2`- or `SO2`-prominent station from CPCB's daily bulletin (e.g., `Dewas NO2` or `Kohima SO2`) to elevate confidence on `NO2`/`SO2`/`O3`/`NH3` from `Moderate-High` to `Proven`.

---

## 6. Reference URLs Inspected in This Session
- Live API Resource: `https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`
- OGD Catalog Page: `https://data.gov.in/resource/real-time-air-quality-index-various-locations`
- CPCB Official AQI Portal: `https://airquality.cpcb.gov.in/AQI_India/`
- CPCB Official Daily Bulletin (1 Dec 2026 @ 4 PM IST): `https://www.cpcb.gov.in/upload/Downloads/AQI_Bulletin_20261201.pdf`
- AQICN Bengaluru CPCB Mirrors: `https://aqicn.org/city/india/bengaluru/silk-board/`, `/jayanagar-5th-block/`, `/hebbal/`
