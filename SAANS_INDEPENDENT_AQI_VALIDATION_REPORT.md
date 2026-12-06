# SAANS Independent Scientific Validation Report — CPCB NAQI Engine

**Validation Date:** 2 December 2026, 01:14 IST  
**Target Under Validation:** `backend/app/services/aqi_engine.py` (and upstream/downstream callers in `cpcb_datagov.py`, `overview.py`, `stations.py`, `open_meteo_service.py`)  
**Policy Followed:** Read-only scientific validation of production code; independent CPCB IND-AQI reference implemented in `backend/tests/services/test_independent_cpcb_reference.py` (`92` vectors executed; `203` total backend tests passing).

---

## 1. Confirmed Correctness (Verified Against Official CPCB / IIT Kanpur IND-AQI)

| Criterion | Finding | Verification Evidence |
| :--- | :--- | :--- |
| **Core Linear Interpolation Structure** | **Confirmed at anchors (`0..400`) & band midpoints** | All **42** exact CPCB tier boundaries `(0, B1, B2, B3, B4, B5)` -> `(0, 50, 100, 200, 300, 400)` and **35** band midpoints across `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`, and `NH3` match the independent reference implementation identically (`77` agreement test vectors pass). |
| **Minimum Parameter Criteria** | **Confirmed** | Requires `len(sub_indices) >= 3` AND `("PM2.5" in sub_indices or "PM10" in sub_indices)`. Gaseous-only inputs (`NO2, SO2, O3, CO`) and `<3` pollutant inputs correctly yield `(None, None, ...)` in `calculate_overall_aqi`. |
| **Maximum Operator Rule** | **Confirmed** | Overall AQI equals `max(sub_indices.values())` when eligible (`test_saans_matches_cpcb_eligibility_and_max_operator`), preventing clean parameters from diluting high pollutants. |
| **Category Cutoffs (`0–500`)** | **Confirmed for `>= 0`** | `Good (<=50)`, `Satisfactory (51–100)`, `Moderate (101–200)`, `Poor (201–300)`, `Very Poor (301–400)`, `Severe (>400)` match official CPCB health category labels. |
| **Official Concentration Units** | **Confirmed in Engine (`µg/m³` & `mg/m³`)** | `PM2.5`, `PM10`, `NO2`, `SO2`, `O3`, `NH3` use `µg/m³`; `CO` uses `mg/m³`. `open_meteo_service.py` divides Open-Meteo `CO` (`µg/m³`) by `1000.0` before calling `calculate_overall_aqi(..., convert_cpcb_co_subindex=False)`. |
| **Missing / Negative / Non-Finite Filtering** | **Confirmed** | `None`, `NaN`, `Inf`, `< 0`, and unknown pollutants are excluded with explicit audit messages recorded in `notes`. |

---

## 2. Documented Discrepancies (Proven via Independent Reference Tests)

### Discrepancy 1: Lower-Bound Breakpoint `+1` Shift (`(B_lo + 0.1, I_lo + 1)` vs Continuous `(B_lo, I_lo)`)
- **Production Behavior (`aqi_engine.py` lines 30–86 & 148–153):** `NAQI_BREAKPOINTS` uses printed-brochure lower endpoints `(30.1, 60.0, 51, 100)` instead of continuous IIT Kanpur / CPCB endpoints `(30.0, 60.0, 50, 100)` (plus an ad-hoc linear bridge across `[c_hi, next_c_lo]`).
- **Mathematical Effect:** Shifts sub-indices up by **+1 AQI point** near every lower category threshold (`30.0 < c <= 65` etc.):
  - `PM2.5 = 61.0`: Reference = **`103`**, SAANS = **`104`**
  - `PM2.5 = 69.67` *(live Dec 1 Bengaluru average)*: Reference = **`132`**, SAANS = **`133`**
  - `PM2.5 = 30.08`: Reference = **`50`** (`Good`), SAANS = **`51`** (`Satisfactory`)
  - `PM10 = 50.1`: Reference = **`50`**, SAANS = **`51`**
  - `CO = 1.01`: Reference = **`50`**, SAANS = **`51`**
  - `CO = 2.01`: Reference = **`100`**, SAANS = **`101`**

### Discrepancy 2: Severe Band (`> 400`) Arbitrary Upper Ceilings vs IIT Kanpur Slopes (`14–79` AQI Point Errors)
- **Production Behavior (`aqi_engine.py` lines 37, 45, 53, 61, 69, 77, 85):** Defines finite `I_hi = 500` ceilings `(PM2.5: 500, PM10: 600, NO2: 1000, SO2: 2000, CO: 50, O3: 1000, NH3: 2500)` that do **not** appear in official IIT Kanpur / CPCB formulas, which continue linearly using the Band 4/Severe span `[130, 80, 120, 800, 17, 540, 600]`.
- **Verified Numerical Divergences:**
  - `PM2.5 = 380.0 µg/m³`: Reference (`250 + 130` slope -> capped `500`) = **`500`**, SAANS = **`452`** (**-48 pts**)
  - `PM10 = 510.0 µg/m³`: Reference (`430 + 80`) = **`500`**, SAANS = **`448`** (**-52 pts**)
  - `NO2 = 520.0 µg/m³`: Reference (`400 + 120`) = **`500`**, SAANS = **`421`** (**-79 pts**)
  - `SO2 = 2000.0 µg/m³`: Reference (`1600 + 800`) = **`450`**, SAANS = **`500`** (**+50 pts**)
  - `O3 = 1000.0 µg/m³`: Reference (`748 + 540`) = **`447`**, SAANS = **`500`** (**+53 pts**)
  - `NH3 = 2400.0 µg/m³`: Reference (`1800 + 600`) = **`500`**, SAANS = **`486`** (**-14 pts**)

### Discrepancy 3: Averaging Period Mismatch (Open-Meteo 1-Hour Forecasts & Station 24-Hour Mixing)
- **Official Requirement:** CPCB NAQI requires **24-hour rolling averages** for `PM2.5, PM10, NO2, SO2, NH3` and **8-hour rolling averages** for `CO, O3`.
- **Production Behavior:**
  - `open_meteo_service.py` (lines 348, 395) feeds **1-hour instantaneous forecast values** straight into `calculate_overall_aqi()` without 24h/8h rolling aggregation.
  - `stations.py` allows pollutants within a **±24-hour** window (`86400s`) to combine into a single station NAQI, even if `CO`/`O3` is 18h out of phase with `PM2.5`.
  - `data.gov.in` `avg_value` averaging windows are accepted without runtime verification of 16/24-hour data completeness.

### Discrepancy 4: Heuristic `CO <= 10.0` Threshold & Minor Contract Edge Cases
- **`CO <= 10.0` Misclassification (`normalize_co_reading`):**
  - If CPCB `3b01bcb8` emits a clean sub-index `CO = 8` (`= 0.16 mg/m³`), SAANS evaluates it as `8.0 mg/m³` -> sub-index **`175` (`Moderate`)** instead of **`8` (`Good`)**.
  - If a true raw-concentration sensor emits `12.0 mg/m³` (with `convert_cpcb_co_subindex=True`), SAANS converts it as sub-index **`12`** instead of **`229` (`Poor`)**.
- **`get_aqi_category(-5)` (`aqi_engine.py` line 113):** `rounded <= 50` returns `"Good"` for negative numbers when called directly.
- **`dominant_pollutant` on Ineligible Calculations (`aqi_engine.py` line 306):** Still returns a non-`None` `dominant_pollutant` when `aqi_value is None` (`can_calculate_aqi == False`), which callers can misread if they don't also check `can_calculate_aqi`.

---

## 3. Critical Unresolved Source Ambiguities (`data.gov.in` `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`)

1. **Sub-Indices vs. Raw Concentrations Across ALL 7 Pollutants in `data.gov.in`:**
   - Resource `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` is titled *"Real time Air Quality Index from various locations"*, omits `pollutant_unit` in real API JSON payloads (causing `cpcb_datagov.py` to infer `mg/m³` / `μg/m³` defaults), and **1,921 / 1,921 (100.0%)** persisted `station_measurements` rows in Supabase across **all 7 pollutants** (`CO`: `11–101`, `NH3`: `0–5`, `PM2.5`: `6–132`, `PM10`: `25–166`, `NO2`: `7–42`, `SO2`: `3–36`, `O3`: `0–119`) are **exact integers**.
   - Authoritative secondary sources conflict: OGD schema tutorials label `pollutant_avg` as raw concentration, whereas CPCB developer analyses state `3b01bcb8` publishes **CPCB AQI sub-indices** across pollutants.
   - **Scientific Risk:** While `CO = 11–101` cannot physically be `mg/m³` in Bengaluru (proving `CO` is a `0–500` sub-index), if `PM2.5`, `PM10`, `NO2`, `SO2`, `O3`, and `NH3` from `3b01bcb8` are *also* pre-computed integer sub-indices rather than `µg/m³`, SAANS is **double-indexing** them (e.g., turning Dec 1 citywide `69.67` [`Satisfactory`] into `133` [`Moderate`], and Silk Board `95` [`Satisfactory`] into `217` [`Poor`]). Cross-checking against CPCB's CAAQMS portal / SAMEER station-level AQI during an active `data.gov.in` fetch window is required before changing ingestion semantics.
2. **`CO` `0–10` Overlap:** Without explicit upstream `unit` or scale metadata from `data.gov.in`, integers `0–10` in `CO` are inherently ambiguous between `0–10 mg/m³` and `0–10` Good sub-index.
3. **Omitted `Pb` (Lead):** CPCB's 8th NAQI parameter (`24h Pb`, `0–3.5+ µg/m³`) is absent from CAAQMS continuous monitoring feeds.

---

## 4. Recommended Corrections (Do Not Apply Until Approved)

1. **Align `NAQI_BREAKPOINTS` to Continuous Official IITK/CPCB Equations:**
   - Replace `(30.1, 60.0, 51, 100)` with `(30.0, 60.0, 50, 100)` across all 6 interior bands (`I_lo = 0, 50, 100, 200, 300, 400`), eliminating both `+1` threshold shifts and the need for decimal gap-bridging.
   - Update Severe (`> 400`) slopes to IITK spans (`[130, 80, 120, 800, 17, 540, 600]`), capped explicitly at `500` (or documented if unclamped >500 Severe+ display is desired).
2. **Enforce Explicit Scale/Source Provenance Instead of `CO <= 10.0` Thresholding:**
   - Store `measurement_scale` (`"concentration"` vs `"cpcb_subindex"`) per feed at ingestion (`cpcb_datagov` vs `open_meteo` vs `openaq`), stop storing sub-index numbers with `unit = "mg/m³"`, and verify against live CPCB SAMEER/CCR station values whether `PM2.5`–`NH3` in `3b01bcb8` are sub-indices or raw `µg/m³`.
3. **Compute Rolling 24h / 8h Averages Before Scoring Open-Meteo Forecast AQI:**
   - Compute rolling 24h means (`PM2.5, PM10, NO2, SO2, NH3`) and rolling 8h means (`CO, O3`) over `cams_forecast_data` (or explicitly label forecast AQI as *"Instantaneous 1-hour CPCB-indexed projection"* if hourly values are displayed directly).
4. **Tighten API Contract Edge Cases:**
   - Raise/return `None` or `"Invalid"` on `get_aqi_category(aqi < 0)` and return `dominant_pollutant = None` (moving any provisional highest sub-index to `notes`) when `can_calculate_aqi` is `False`.
