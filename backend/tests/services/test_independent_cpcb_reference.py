"""
Independent Scientific Validation Reference Suite for Indian CPCB NAQI (IND-AQI).

Implemented independently from official CPCB / IIT Kanpur Technical Document
('National Air Quality Index', CUPS/2014-15) breakpoints and piecewise linear equations:
  - Continuous bracket transitions: (B_lo, B_hi, I_lo, I_hi) with I_lo in {0, 50, 100, 200, 300, 400}
  - Severe (>400) slope continuation using IITK-defined Severe spans:
      PM2.5: 130 (250->380), PM10: 80 (430->510), NO2: 120 (400->520),
      SO2: 800 (1600->2400), CO: 17 (34->51), O3: 540 (748->1288), NH3: 600 (1800->2400)
  - Minimum criteria: >= 3 pollutant sub-indices including at least one of PM2.5 or PM10
  - Overall AQI = max(sub_indices)

Tests both confirmed agreements and exact mathematical discrepancies against
app.services.aqi_engine WITHOUT modifying production code.
"""

import math
from typing import Dict, Optional, Tuple
import pytest

from app.services.aqi_engine import (
    calculate_aqi_from_sub_indices,
    calculate_overall_aqi,
    calculate_sub_index,
    get_aqi_category,
)


# Official IITK / CPCB continuous segment tables:
# (B_lo, B_hi, I_lo, I_hi) for Bands 0..4, plus Band 5 (B_5, span_5)
INDEPENDENT_CPCB_SEGMENTS = {
    "PM2.5": {
        "bands": [
            (0.0, 30.0, 0, 50),
            (30.0, 60.0, 50, 100),
            (60.0, 90.0, 100, 200),
            (90.0, 120.0, 200, 300),
            (120.0, 250.0, 300, 400),
        ],
        "severe_base": 250.0,
        "severe_span": 130.0,
    },
    "PM10": {
        "bands": [
            (0.0, 50.0, 0, 50),
            (50.0, 100.0, 50, 100),
            (100.0, 250.0, 100, 200),
            (250.0, 350.0, 200, 300),
            (350.0, 430.0, 300, 400),
        ],
        "severe_base": 430.0,
        "severe_span": 80.0,
    },
    "NO2": {
        "bands": [
            (0.0, 40.0, 0, 50),
            (40.0, 80.0, 50, 100),
            (80.0, 180.0, 100, 200),
            (180.0, 280.0, 200, 300),
            (280.0, 400.0, 300, 400),
        ],
        "severe_base": 400.0,
        "severe_span": 120.0,
    },
    "SO2": {
        "bands": [
            (0.0, 40.0, 0, 50),
            (40.0, 80.0, 50, 100),
            (80.0, 380.0, 100, 200),
            (380.0, 800.0, 200, 300),
            (800.0, 1600.0, 300, 400),
        ],
        "severe_base": 1600.0,
        "severe_span": 800.0,
    },
    "CO": {
        "bands": [
            (0.0, 1.0, 0, 50),
            (1.0, 2.0, 50, 100),
            (2.0, 10.0, 100, 200),
            (10.0, 17.0, 200, 300),
            (17.0, 34.0, 300, 400),
        ],
        "severe_base": 34.0,
        "severe_span": 17.0,
    },
    "O3": {
        "bands": [
            (0.0, 50.0, 0, 50),
            (50.0, 100.0, 50, 100),
            (100.0, 168.0, 100, 200),
            (168.0, 208.0, 200, 300),
            (208.0, 748.0, 300, 400),
        ],
        "severe_base": 748.0,
        "severe_span": 540.0,
    },
    "NH3": {
        "bands": [
            (0.0, 200.0, 0, 50),
            (200.0, 400.0, 50, 100),
            (400.0, 800.0, 100, 200),
            (800.0, 1200.0, 200, 300),
            (1200.0, 1800.0, 300, 400),
        ],
        "severe_base": 1800.0,
        "severe_span": 600.0,
    },
}


def reference_sub_index(pollutant: str, concentration: float, cap_at_500: bool = True) -> Optional[int]:
    """Independent CPCB IND-AQI continuous piecewise sub-index calculator."""
    if concentration is None or not math.isfinite(concentration) or concentration < 0:
        return None
    spec = INDEPENDENT_CPCB_SEGMENTS.get(pollutant)
    if not spec:
        return None

    for b_lo, b_hi, i_lo, i_hi in spec["bands"]:
        if concentration <= b_hi:
            val = i_lo + ((i_hi - i_lo) / (b_hi - b_lo)) * (concentration - b_lo)
            return round(val)

    severe = 400.0 + ((concentration - spec["severe_base"]) * 100.0 / spec["severe_span"])
    if cap_at_500:
        severe = min(500.0, severe)
    return round(severe)


def reference_overall_aqi(concentrations: Dict[str, float]) -> Tuple[Optional[int], Optional[str], Dict[str, int]]:
    """Independent CPCB overall NAQI aggregator."""
    subs: Dict[str, int] = {}
    for code, conc in concentrations.items():
        s = reference_sub_index(code, conc)
        if s is not None:
            subs[code] = s
    if len(subs) < 3 or ("PM2.5" not in subs and "PM10" not in subs):
        return None, None, subs
    dom = max(subs, key=lambda k: subs[k])
    return subs[dom], dom, subs


# ---------------------------------------------------------------------------
# 1. CONFIRMED CORRECTNESS: Anchors, Mid-Band Vectors, Rules & Units
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "pollutant,conc",
    [
        # Exact CPCB breakpoint anchors (0, 50, 100, 200, 300, 400)
        ("PM2.5", 0.0), ("PM2.5", 30.0), ("PM2.5", 60.0), ("PM2.5", 90.0), ("PM2.5", 120.0), ("PM2.5", 250.0),
        ("PM10", 0.0), ("PM10", 50.0), ("PM10", 100.0), ("PM10", 250.0), ("PM10", 350.0), ("PM10", 430.0),
        ("NO2", 0.0), ("NO2", 40.0), ("NO2", 80.0), ("NO2", 180.0), ("NO2", 280.0), ("NO2", 400.0),
        ("SO2", 0.0), ("SO2", 40.0), ("SO2", 80.0), ("SO2", 380.0), ("SO2", 800.0), ("SO2", 1600.0),
        ("CO", 0.0), ("CO", 1.0), ("CO", 2.0), ("CO", 10.0), ("CO", 17.0), ("CO", 34.0),
        ("O3", 0.0), ("O3", 50.0), ("O3", 100.0), ("O3", 168.0), ("O3", 208.0), ("O3", 748.0),
        ("NH3", 0.0), ("NH3", 200.0), ("NH3", 400.0), ("NH3", 800.0), ("NH3", 1200.0), ("NH3", 1800.0),
        # Band midpoints
        ("PM2.5", 15.0), ("PM2.5", 45.0), ("PM2.5", 75.0), ("PM2.5", 105.0), ("PM2.5", 185.0),
        ("PM10", 25.0), ("PM10", 75.0), ("PM10", 175.0), ("PM10", 300.0), ("PM10", 390.0),
        ("NO2", 20.0), ("NO2", 60.0), ("NO2", 130.0), ("NO2", 230.0), ("NO2", 340.0),
        ("SO2", 20.0), ("SO2", 60.0), ("SO2", 230.0), ("SO2", 590.0), ("SO2", 1200.0),
        ("CO", 0.5), ("CO", 1.5), ("CO", 6.0), ("CO", 13.5), ("CO", 25.5),
        ("O3", 25.0), ("O3", 75.0), ("O3", 134.0), ("O3", 188.0), ("O3", 478.0),
        ("NH3", 100.0), ("NH3", 300.0), ("NH3", 600.0), ("NH3", 1000.0), ("NH3", 1500.0),
    ],
)
def test_saans_matches_independent_cpcb_anchors_and_midpoints(pollutant, conc):
    """SAANS agrees exactly with official CPCB at all bracket endpoints (<=400) and midpoints."""
    assert calculate_sub_index(pollutant, conc) == reference_sub_index(pollutant, conc)


def test_saans_matches_cpcb_eligibility_and_max_operator():
    """Verify >=3 parameters + PM2.5/PM10 requirement and max sub-index rule match reference."""
    # Eligible multi-pollutant vector (using raw mg/m³ CO <= 10)
    vec = {"PM2.5": 45.0, "PM10": 175.0, "NO2": 60.0, "CO": 1.5}
    ref_aqi, ref_dom, ref_subs = reference_overall_aqi(vec)
    saans_aqi, saans_cat, saans_dom, saans_subs, _ = calculate_overall_aqi(vec)
    assert saans_aqi == ref_aqi == 150
    assert saans_dom == ref_dom == "PM10"
    assert saans_cat == "Moderate"
    assert saans_subs == ref_subs

    # Gaseous only (missing PM2.5 and PM10) -> ineligible
    gases_only = {"NO2": 60.0, "SO2": 60.0, "O3": 75.0, "CO": 1.5}
    ref_g_aqi, _, _ = reference_overall_aqi(gases_only)
    s_g_aqi, s_g_cat, _, _, _ = calculate_overall_aqi(gases_only)
    assert ref_g_aqi is None
    assert s_g_aqi is None
    assert s_g_cat is None

    # Fewer than 3 pollutants -> ineligible
    two_only = {"PM2.5": 75.0, "PM10": 175.0}
    ref_t_aqi, _, _ = reference_overall_aqi(two_only)
    s_t_aqi, _, _, _, _ = calculate_overall_aqi(two_only)
    assert ref_t_aqi is None
    assert s_t_aqi is None


# ---------------------------------------------------------------------------
# 2. EXACT PARITY VERIFICATION AFTER CONTINUOUS CPCB ALIGNMENT
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "pollutant,conc",
    [
        ("PM2.5", 61.0),
        ("PM2.5", 69.67),
        ("PM2.5", 30.08),
        ("PM10", 50.1),
        ("CO", 1.01),
        ("CO", 2.01),
    ],
)
def test_exact_parity_at_continuous_boundaries(pollutant, conc):
    """Production calculate_sub_index now matches IITK/CPCB continuous brackets with zero +1 shift."""
    assert calculate_sub_index(pollutant, conc) == reference_sub_index(pollutant, conc)


@pytest.mark.parametrize(
    "pollutant,conc",
    [
        ("PM2.5", 380.0),
        ("PM10", 510.0),
        ("NO2", 520.0),
        ("SO2", 2000.0),
        ("O3", 1000.0),
        ("NH3", 2400.0),
    ],
)
def test_exact_parity_in_severe_band(pollutant, conc):
    """Production Severe slopes now match IIT Kanpur CPCB CUPS/2014-15 Severe spans exactly."""
    assert calculate_sub_index(pollutant, conc) == reference_sub_index(pollutant, conc, cap_at_500=True)


def test_separated_co_concentration_vs_subindex_paths():
    """
    Verify separation of sub-index vs physical concentration eliminates CO ambiguity:
    1) Clean CPCB sub-index CO=8 remains sub-index 8 via calculate_aqi_from_sub_indices.
    2) Ambient CO=12.0 mg/m3 maps to sub-index 229 via concentration path.
    """
    aqi_sub, _, _, subs_sub, _ = calculate_aqi_from_sub_indices({"PM2.5": 45, "PM10": 60, "CO": 8})
    assert subs_sub["CO"] == 8
    assert aqi_sub == 60

    aqi_conc, _, _, subs_conc, _ = calculate_overall_aqi({"PM2.5": 20.0, "PM10": 35.0, "CO": 12.0})
    assert subs_conc["CO"] == reference_sub_index("CO", 12.0) == 229
    assert aqi_conc == 229


def test_ineligible_overall_aqi_clears_dominant_pollutant():
    """When CPCB criteria fail (<3 pollutants), dominant_pollutant is strictly None."""
    assert get_aqi_category(15) == "Good"
    aqi, cat, dom, _, _ = calculate_overall_aqi({"PM2.5": 75.0, "PM10": 80.0})
    assert aqi is None
    assert cat is None
    assert dom is None
