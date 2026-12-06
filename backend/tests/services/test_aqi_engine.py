import pytest
from app.services.aqi_engine import (
    MixedSemanticsError,
    SEMANTICS_CPCB_SUBINDEX,
    SEMANTICS_MODELLED_CONCENTRATION,
    calculate_aqi_from_concentrations,
    calculate_aqi_from_sub_indices,
    calculate_overall_aqi,
    calculate_sub_index,
    get_aqi_category,
    sub_index_to_concentration,
    validate_homogeneous_semantics,
)


@pytest.mark.parametrize(
    "code,conc,expected_sub",
    [
        # PM2.5 across all 6 CPCB continuous bands (severe ceiling 380)
        ("PM2.5", 0.0, 0),
        ("PM2.5", 30.0, 50),
        ("PM2.5", 45.0, 75),
        ("PM2.5", 60.0, 100),
        ("PM2.5", 75.0, 150),
        ("PM2.5", 95.0, 217),
        ("PM2.5", 185.0, 350),
        ("PM2.5", 380.0, 500),
        ("PM2.5", 650.0, 500),  # Severe ceiling cap
        # PM10 across key CPCB continuous bands (severe ceiling 510)
        ("PM10", 50.0, 50),
        ("PM10", 100.0, 100),
        ("PM10", 175.0, 150),
        ("PM10", 300.0, 250),
        ("PM10", 390.0, 350),
        ("PM10", 510.0, 500),
        # NO2
        ("NO2", 40.0, 50),
        ("NO2", 80.0, 100),
        ("NO2", 130.0, 150),
        ("NO2", 230.0, 250),
        ("NO2", 520.0, 500),
        # SO2
        ("SO2", 40.0, 50),
        ("SO2", 80.0, 100),
        ("SO2", 230.0, 150),
        ("SO2", 590.0, 250),
        ("SO2", 2400.0, 500),
        # CO (mg/m3)
        ("CO", 0.5, 25),
        ("CO", 1.0, 50),
        ("CO", 1.5, 75),
        ("CO", 2.0, 100),
        ("CO", 6.0, 150),
        ("CO", 13.5, 250),
        ("CO", 51.0, 500),
        # O3
        ("O3", 50.0, 50),
        ("O3", 100.0, 100),
        ("O3", 134.0, 150),
        ("O3", 188.0, 250),
        ("O3", 1288.0, 500),
        # NH3
        ("NH3", 100.0, 25),
        ("NH3", 200.0, 50),
        ("NH3", 300.0, 75),
        ("NH3", 600.0, 150),
        ("NH3", 2400.0, 500),
    ],
)
def test_calculate_sub_index_all_seven_pollutants(code, conc, expected_sub):
    assert calculate_sub_index(code, conc) == expected_sub


@pytest.mark.parametrize(
    "code,boundary_conc,expected",
    [
        ("PM2.5", 30.05, 50),
        ("PM2.5", 60.05, 100),
        ("PM2.5", 90.05, 200),
        ("PM10", 50.05, 50),
        ("PM10", 100.05, 100),
        ("NO2", 40.05, 50),
        ("SO2", 80.05, 100),
        ("CO", 1.005, 50),
        ("CO", 2.005, 100),
        ("O3", 50.05, 50),
        ("NH3", 200.05, 50),
    ],
)
def test_calculate_sub_index_continuous_boundaries(code, boundary_conc, expected):
    sub = calculate_sub_index(code, boundary_conc)
    assert sub == expected


@pytest.mark.parametrize("bad_val", [-0.1, -999.0, float("nan"), float("inf"), float("-inf"), None, True])
def test_calculate_sub_index_rejects_invalid_values(bad_val):
    assert calculate_sub_index("PM2.5", bad_val) is None


def test_sub_index_aggregation_prevents_double_indexing_and_matches_dec1_bengaluru():
    """
    Regression test: Dec 1 Bengaluru CPCB 3b01bcb8 sub-index averages MUST yield AQI 90 (Satisfactory, PM10),
    NOT double-indexed 133 (Moderate, PM2.5).
    """
    dec1_means = {
        "PM2.5": 69.67,
        "PM10": 89.86,
        "NO2": 42.12,
        "SO2": 10.67,
        "CO": 41.12,
        "O3": 45.78,
        "NH3": 3.88,
    }
    aqi, cat, dom, subs, notes = calculate_aqi_from_sub_indices(dec1_means)
    assert aqi == 90
    assert cat == "Satisfactory"
    assert dom == "PM10"
    assert subs["PM2.5"] == 70
    assert subs["CO"] == 41
    assert "pre-computed CPCB sub-indices" in notes

    # Silk Board exact check: PM2.5=95 must stay 95 (Satisfactory), NEVER 217 (Poor)
    sb_aqi, sb_cat, sb_dom, sb_subs, _ = calculate_aqi_from_sub_indices(
        {"PM2.5": 95, "PM10": 94, "CO": 50, "O3": 46, "NO2": 42, "SO2": 11, "NH3": 4}
    )
    assert sb_aqi == 95
    assert sb_cat == "Satisfactory"
    assert sb_dom == "PM2.5"
    assert sb_subs["PM2.5"] == 95

    # Low CO sub-index (6) must stay sub-index 6, NEVER interpreted as 6 mg/m3 (-> 150)
    low_co_aqi, low_co_cat, low_co_dom, low_co_subs, _ = calculate_aqi_from_sub_indices(
        {"PM2.5": 40, "PM10": 55, "CO": 6}
    )
    assert low_co_subs["CO"] == 6
    assert low_co_aqi == 55
    assert low_co_cat == "Satisfactory"
    assert low_co_dom == "PM10"


def test_sub_index_aggregation_caps_above_500_and_enforces_criteria():
    # Insufficient (<3 parameters) -> None AQI and None dominant_pollutant
    aqi_insuf, cat_insuf, dom_insuf, subs_insuf, notes_insuf = calculate_aqi_from_sub_indices(
        {"PM2.5": 80, "PM10": 90}
    )
    assert aqi_insuf is None
    assert cat_insuf is None
    assert dom_insuf is None
    assert "insufficient parameters" in notes_insuf

    # Missing PM -> None
    aqi_nopm, _, dom_nopm, _, notes_nopm = calculate_aqi_from_sub_indices(
        {"NO2": 40, "SO2": 15, "CO": 30}
    )
    assert aqi_nopm is None
    assert dom_nopm is None
    assert "missing mandatory particulate" in notes_nopm

    # >500 capped cleanly with note
    aqi_cap, cat_cap, dom_cap, subs_cap, notes_cap = calculate_aqi_from_sub_indices(
        {"PM2.5": 650, "PM10": 100, "NO2": 40}
    )
    assert aqi_cap == 500
    assert cat_cap == "Severe"
    assert dom_cap == "PM2.5"
    assert subs_cap["PM2.5"] == 500
    assert "exceeded 500" in notes_cap


def test_concentration_path_enforces_averaging_windows_and_no_co_heuristic():
    # 1-hour snapshots MUST NOT produce official CPCB AQI when enforce_averaging_windows=True
    aqi_1h, cat_1h, dom_1h, subs_1h, notes_1h = calculate_aqi_from_concentrations(
        {"PM2.5": 65.0, "PM10": 110.0, "NO2": 40.0, "CO": 12.0},
        averaging_hours={"PM2.5": 1, "PM10": 1, "NO2": 1, "CO": 1},
        enforce_averaging_windows=True,
    )
    assert aqi_1h is None
    assert cat_1h is None
    assert dom_1h is None
    assert subs_1h == {}
    assert "insufficient rolling window" in notes_1h

    # Genuine >=16/24h & >=6/8h windows produce valid physical NAQI (CO=12 mg/m3 -> 229 Poor)
    aqi_ok, cat_ok, dom_ok, subs_ok, _ = calculate_aqi_from_concentrations(
        {"PM2.5": 20.0, "PM10": 35.0, "CO": 12.0},
        averaging_hours={"PM2.5": 18, "PM10": 20, "CO": 8},
        enforce_averaging_windows=True,
    )
    assert subs_ok["CO"] == 229
    assert aqi_ok == 229
    assert cat_ok == "Poor"
    assert dom_ok == "CO"


def test_mixed_semantics_rejected():
    with pytest.raises(MixedSemanticsError):
        validate_homogeneous_semantics([SEMANTICS_CPCB_SUBINDEX, SEMANTICS_MODELLED_CONCENTRATION])

    with pytest.raises(MixedSemanticsError):
        validate_homogeneous_semantics(["cpcb_subindex"], ["aqi_subindex", "μg/m³"])

    aqi, _, _, _, notes = calculate_aqi_from_sub_indices(
        {"PM2.5": 70, "PM10": 90, "NO2": 30},
        semantics_by_pollutant={"PM2.5": SEMANTICS_CPCB_SUBINDEX, "NO2": SEMANTICS_MODELLED_CONCENTRATION},
    )
    assert aqi is None
    assert "Refused aggregation" in notes


def test_overall_aqi_records_exclusions_ties_and_ceiling():
    aqi, cat, dom, _, notes = calculate_overall_aqi(
        {
            "PM2.5": 60.0,       # sub-index 100
            "PM10": 100.0,       # sub-index 100 (tie)
            "NO2": 40.0,         # sub-index 50
            "SO2": -5.0,         # negative -> excluded
            "O3": float("nan"),  # non-finite -> excluded
            "Pb": 0.4,           # unsupported -> excluded
            "NH3": None,         # null -> excluded
        }
    )
    assert aqi == 100
    assert cat == "Satisfactory"
    assert dom == "PM2.5"
    assert "Equal maximum sub-index (100) shared by PM2.5, PM10" in notes
    assert "Excluded SO2: negative concentration (-5.0)" in notes
    assert "Excluded O3: non-finite value" in notes
    assert "Excluded PB: no CPCB NAQI breakpoint table" in notes
    assert "Excluded NH3: null value" in notes


def test_sub_index_to_concentration_inversion():
    assert sub_index_to_concentration("PM2.5", 70) == pytest.approx(42.0, abs=0.5)
    assert sub_index_to_concentration("CO", 50) == pytest.approx(1.0, abs=0.05)
    assert get_aqi_category(50) == "Good"
    assert get_aqi_category(100) == "Satisfactory"
    assert get_aqi_category(200) == "Moderate"
    assert get_aqi_category(300) == "Poor"
    assert get_aqi_category(400) == "Very Poor"
    assert get_aqi_category(401) == "Severe"
