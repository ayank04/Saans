"""
Indian National Air Quality Index (NAQI) Calculation Engine.

Supports two strictly separated calculation paths to prevent double-indexing:
1. Sub-index aggregation path (`calculate_aqi_from_sub_indices`):
   For pre-computed 0-500 integer CPCB AQI sub-indices (e.g. data.gov.in resource
   3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69). Aggregates sub-indices directly via CPCB
   maximum-operator rules without running concentration breakpoint interpolation.
2. Physical concentration NAQI path (`calculate_aqi_from_concentrations`):
   For verified physical mass concentrations (e.g. Open-Meteo/CAMS ug/m3 and CO
   in mg/m3). Enforces CPCB continuous breakpoint interpolation and 24h/8h rolling
   averaging windows (>=16/24h for particulates/NO2/SO2/NH3, >=6/8h for CO/O3).

In both paths:
- Overall AQI requires >= 3 valid pollutants, including at least one of PM2.5 or PM10.
- Overall AQI = max(sub-indices).
- Dominant pollutant is the pollutant holding the maximum sub-index (None if AQI is None).
- Mixing sub-index and concentration semantics in a single calculation is rejected.
"""

import math
from typing import Any, Dict, Iterable, List, Optional, Tuple

SEMANTICS_CPCB_SUBINDEX = "cpcb_subindex"
SEMANTICS_MODELLED_CONCENTRATION = "modelled_concentration"
SEMANTICS_DERIVED_CONCENTRATION = "derived_concentration"
SEMANTICS_CPCB_CONCENTRATION = "cpcb_concentration"
SEMANTICS_OPENAQ_CONCENTRATION = "openaq_concentration"
SEMANTICS_USER_SUBMITTED = "user_submitted"

SUBINDEX_SEMANTICS = {SEMANTICS_CPCB_SUBINDEX}
CONCENTRATION_SEMANTICS = {
    SEMANTICS_MODELLED_CONCENTRATION,
    SEMANTICS_DERIVED_CONCENTRATION,
    SEMANTICS_CPCB_CONCENTRATION,
    SEMANTICS_OPENAQ_CONCENTRATION,
}


class MixedSemanticsError(ValueError):
    """Raised when sub-index records and physical concentration records are mixed."""


# CPCB 2009 National Ambient Air Quality Standards (NAAQS) 24h / 8h thresholds
# Applies ONLY to physical concentrations, NEVER to CPCB AQI sub-indices.
CPCB_STANDARDS = {
    "PM2.5": {"name": "Fine Particulate Matter (PM2.5)", "limit": 60.0, "unit": "μg/m³", "averaging": "24h"},
    "PM10": {"name": "Coarse Particulate Matter (PM10)", "limit": 100.0, "unit": "μg/m³", "averaging": "24h"},
    "NO2": {"name": "Nitrogen Dioxide (NO2)", "limit": 80.0, "unit": "μg/m³", "averaging": "24h"},
    "SO2": {"name": "Sulphur Dioxide (SO2)", "limit": 80.0, "unit": "μg/m³", "averaging": "24h"},
    "CO": {"name": "Carbon Monoxide (CO)", "limit": 2.0, "unit": "mg/m³", "averaging": "8h"},
    "O3": {"name": "Ozone (O3)", "limit": 100.0, "unit": "μg/m³", "averaging": "8h"},
    "NH3": {"name": "Ammonia (NH3)", "limit": 400.0, "unit": "μg/m³", "averaging": "24h"},
}

# Official CPCB averaging periods and minimum hourly completeness (CPCB NAQI CUPS/2014-15)
CPCB_AVERAGING_WINDOWS: Dict[str, Tuple[int, int]] = {
    "PM2.5": (24, 16),
    "PM10": (24, 16),
    "NO2": (24, 16),
    "SO2": (24, 16),
    "NH3": (24, 16),
    "CO": (8, 6),
    "O3": (8, 6),
}

# Official IIT Kanpur / CPCB continuous NAQI Breakpoints: (C_lo, C_hi, I_lo, I_hi)
# Physical concentration units: PM2.5, PM10, NO2, SO2, O3, NH3 in ug/m3; CO in mg/m3.
NAQI_BREAKPOINTS = {
    "PM2.5": [
        (0.0, 30.0, 0, 50),
        (30.0, 60.0, 50, 100),
        (60.0, 90.0, 100, 200),
        (90.0, 120.0, 200, 300),
        (120.0, 250.0, 300, 400),
        (250.0, 380.0, 400, 500),
    ],
    "PM10": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 50, 100),
        (100.0, 250.0, 100, 200),
        (250.0, 350.0, 200, 300),
        (350.0, 430.0, 300, 400),
        (430.0, 510.0, 400, 500),
    ],
    "NO2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 50, 100),
        (80.0, 180.0, 100, 200),
        (180.0, 280.0, 200, 300),
        (280.0, 400.0, 300, 400),
        (400.0, 520.0, 400, 500),
    ],
    "SO2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 50, 100),
        (80.0, 380.0, 100, 200),
        (380.0, 800.0, 200, 300),
        (800.0, 1600.0, 300, 400),
        (1600.0, 2400.0, 400, 500),
    ],
    "CO": [
        (0.0, 1.0, 0, 50),
        (1.0, 2.0, 50, 100),
        (2.0, 10.0, 100, 200),
        (10.0, 17.0, 200, 300),
        (17.0, 34.0, 300, 400),
        (34.0, 51.0, 400, 500),
    ],
    "O3": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 50, 100),
        (100.0, 168.0, 100, 200),
        (168.0, 208.0, 200, 300),
        (208.0, 748.0, 300, 400),
        (748.0, 1288.0, 400, 500),
    ],
    "NH3": [
        (0.0, 200.0, 0, 50),
        (200.0, 400.0, 50, 100),
        (400.0, 800.0, 100, 200),
        (800.0, 1200.0, 200, 300),
        (1200.0, 1800.0, 300, 400),
        (1800.0, 2400.0, 400, 500),
    ],
}

AQI_CATEGORIES = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderate"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]


def _normalize_pollutant_code(pollutant_code: str) -> str:
    code = pollutant_code.strip().upper()
    if code in ("PM_2_5", "PM25"):
        return "PM2.5"
    if code in ("PM_10",):
        return "PM10"
    if code in ("OZONE",):
        return "O3"
    return code


def validate_homogeneous_semantics(
    semantics_values: Iterable[Optional[str]],
    units: Optional[Iterable[Optional[str]]] = None,
) -> str:
    """
    Ensure records aggregated together share non-conflicting measurement semantics.
    Raises MixedSemanticsError if sub-index records and physical concentration records mix.
    Returns the resolved dominant semantics tag if homogeneous.
    """
    norm_sem = {str(s).strip().lower() for s in semantics_values if s}
    has_subindex = bool(norm_sem & SUBINDEX_SEMANTICS)
    has_conc = bool(norm_sem & CONCENTRATION_SEMANTICS)
    if has_subindex and has_conc:
        raise MixedSemanticsError(
            f"Cannot combine sub-index semantics and concentration semantics: {sorted(norm_sem)}"
        )

    if units is not None:
        norm_units = set()
        for u in units:
            if not u:
                continue
            ul = (
                str(u)
                .strip()
                .lower()
                .replace("µ", "u")
                .replace("μ", "u")
                .replace("³", "3")
            )
            norm_units.add(ul)
        if "aqi_subindex" in norm_units and ({"ug/m3", "mg/m3", "ppb", "ppm"} & norm_units):
            raise MixedSemanticsError(
                f"Cannot combine 'aqi_subindex' with physical concentration units: {sorted(norm_units)}"
            )

    if not norm_sem:
        return SEMANTICS_CPCB_SUBINDEX
    if len(norm_sem) > 1 and not norm_sem.issubset(CONCENTRATION_SEMANTICS):
        raise MixedSemanticsError(f"Conflicting measurement semantics: {sorted(norm_sem)}")
    return next(iter(sorted(norm_sem)))


def get_aqi_category(aqi_value: float) -> str:
    """Return Indian CPCB AQI category string."""
    rounded = round(aqi_value)
    if rounded <= 50:
        return "Good"
    if rounded <= 100:
        return "Satisfactory"
    if rounded <= 200:
        return "Moderate"
    if rounded <= 300:
        return "Poor"
    if rounded <= 400:
        return "Very Poor"
    return "Severe"


def calculate_sub_index(pollutant_code: str, concentration: float) -> Optional[int]:
    """
    Calculate sub-index for a single pollutant from physical concentration using
    continuous IIT Kanpur / CPCB piecewise linear breakpoints.
    Returns None if pollutant is unknown, non-finite, or negative.
    """
    if (
        concentration is None
        or not isinstance(concentration, (int, float))
        or isinstance(concentration, bool)
        or not math.isfinite(concentration)
        or concentration < 0
    ):
        return None

    code = _normalize_pollutant_code(pollutant_code)
    breakpoints = NAQI_BREAKPOINTS.get(code)
    if not breakpoints:
        return None

    c_val = float(concentration)
    for c_lo, c_hi, i_lo, i_hi in breakpoints:
        if c_lo <= c_val <= c_hi:
            sub = i_lo + ((i_hi - i_lo) / (c_hi - c_lo)) * (c_val - c_lo)
            return min(500, round(sub))

    if c_val > breakpoints[-1][1]:
        return 500

    return None


def sub_index_to_concentration(pollutant_code: str, sub_index: float) -> Optional[float]:
    """
    Invert the continuous CPCB piecewise linear breakpoint formula to estimate
    derived concentration from a 0-500 AQI sub-index. Callers MUST tag results
    as 'derived_concentration' and never present them as directly measured.
    """
    if (
        sub_index is None
        or not isinstance(sub_index, (int, float))
        or isinstance(sub_index, bool)
        or not math.isfinite(sub_index)
        or sub_index < 0
    ):
        return None

    code = _normalize_pollutant_code(pollutant_code)
    breakpoints = NAQI_BREAKPOINTS.get(code)
    if not breakpoints:
        return None

    capped = min(500.0, float(sub_index))
    for c_lo, c_hi, i_lo, i_hi in breakpoints:
        if i_lo <= capped <= i_hi:
            conc = c_lo + ((c_hi - c_lo) / (i_hi - i_lo)) * (capped - i_lo)
            return round(conc, 2)

    return round(breakpoints[-1][1], 2)


def _finalize_aqi_from_sub_indices(
    sub_indices: Dict[str, int],
    audit_notes: List[str],
    prefix_note: str,
) -> Tuple[Optional[int], Optional[str], Optional[str], Dict[str, int], str]:
    has_particulate = ("PM2.5" in sub_indices) or ("PM10" in sub_indices)
    pollutant_count = len(sub_indices)

    if pollutant_count >= 3 and has_particulate:
        max_sub = max(sub_indices.values())
        tied_dominant = [k for k, v in sub_indices.items() if v == max_sub]
        dominant_pol = tied_dominant[0]
        overall_aqi = max_sub
        category = get_aqi_category(overall_aqi)
        notes = f"{prefix_note} across {pollutant_count} pollutants with dominant {dominant_pol}."
        if len(tied_dominant) > 1:
            audit_notes.append(f"Equal maximum sub-index ({max_sub}) shared by {', '.join(tied_dominant)}.")
        if audit_notes:
            notes += " " + " ".join(audit_notes)
        return overall_aqi, category, dominant_pol, sub_indices, notes

    reasons: List[str] = []
    if pollutant_count < 3:
        reasons.append(f"insufficient parameters ({pollutant_count}/3 required)")
    if not has_particulate:
        reasons.append("missing mandatory particulate matter (PM2.5 or PM10)")

    notes = f"CPCB NAQI criteria not met: {', '.join(reasons)}. Sub-indices reported individually."
    if audit_notes:
        notes += " " + " ".join(audit_notes)

    return None, None, None, sub_indices, notes


def calculate_aqi_from_sub_indices(
    sub_index_values: Dict[str, Any],
    semantics_by_pollutant: Optional[Dict[str, str]] = None,
    source_semantics: str = SEMANTICS_CPCB_SUBINDEX,
) -> Tuple[Optional[int], Optional[str], Optional[str], Dict[str, int], str]:
    """
    Aggregate pre-computed 0-500 CPCB pollutant sub-indices directly via CPCB
    maximum-operator rules WITHOUT running concentration breakpoint interpolation.
    """
    sem_to_check = [source_semantics] + list((semantics_by_pollutant or {}).values())
    try:
        resolved = validate_homogeneous_semantics(sem_to_check)
        if resolved not in SUBINDEX_SEMANTICS:
            raise MixedSemanticsError(
                f"Sub-index aggregation path requires sub-index semantics, got '{resolved}'."
            )
    except MixedSemanticsError as exc:
        return None, None, None, {}, f"Refused aggregation: {exc}"

    sub_indices: Dict[str, int] = {}
    audit_notes: List[str] = []

    for raw_code, raw_val in sub_index_values.items():
        code = _normalize_pollutant_code(raw_code)
        if raw_val is None:
            audit_notes.append(f"Excluded {code}: null value.")
            continue
        if not isinstance(raw_val, (int, float)) or isinstance(raw_val, bool) or not math.isfinite(raw_val):
            audit_notes.append(f"Excluded {code}: non-finite value ({raw_val}).")
            continue
        if raw_val < 0:
            audit_notes.append(f"Excluded {code}: negative sub-index ({raw_val}).")
            continue
        if code not in NAQI_BREAKPOINTS:
            audit_notes.append(f"Excluded {code}: no CPCB NAQI definition.")
            continue

        val = float(raw_val)
        if val > 500.0:
            sub_indices[code] = 500
            audit_notes.append(
                f"{code} sub-index ({val}) exceeded 500 CPCB AQI sub-index scale; capped at 500."
            )
        else:
            sub_indices[code] = round(val)

    return _finalize_aqi_from_sub_indices(
        sub_indices,
        audit_notes,
        prefix_note="Aggregated directly from pre-computed CPCB sub-indices (0-500 scale)",
    )


def calculate_aqi_from_concentrations(
    concentration_values: Dict[str, Any],
    averaging_hours: Optional[Dict[str, int]] = None,
    enforce_averaging_windows: bool = True,
    semantics_by_pollutant: Optional[Dict[str, str]] = None,
    source_semantics: str = SEMANTICS_MODELLED_CONCENTRATION,
) -> Tuple[Optional[int], Optional[str], Optional[str], Dict[str, int], str]:
    """
    Calculate official Indian NAQI from verified physical pollutant concentrations
    (PM2.5, PM10, NO2, SO2, O3, NH3 in ug/m3; CO in mg/m3).

    When enforce_averaging_windows=True (required for hourly streams such as Open-Meteo/CAMS),
    each pollutant MUST meet CPCB's minimum rolling window completeness:
      - 24h pollutants (PM2.5, PM10, NO2, SO2, NH3): >= 16 valid hourly samples
      - 8h pollutants (CO, O3): >= 6 valid hourly samples
    """
    sem_to_check = [source_semantics] + list((semantics_by_pollutant or {}).values())
    try:
        resolved = validate_homogeneous_semantics(sem_to_check)
        if resolved in SUBINDEX_SEMANTICS:
            raise MixedSemanticsError(
                "Concentration NAQI path refused cpcb_subindex input to prevent double-indexing."
            )
    except MixedSemanticsError as exc:
        return None, None, None, {}, f"Refused calculation: {exc}"

    sub_indices: Dict[str, int] = {}
    audit_notes: List[str] = []

    for raw_code, raw_val in concentration_values.items():
        code = _normalize_pollutant_code(raw_code)
        if raw_val is None:
            audit_notes.append(f"Excluded {code}: null value.")
            continue
        if not isinstance(raw_val, (int, float)) or isinstance(raw_val, bool) or not math.isfinite(raw_val):
            audit_notes.append(f"Excluded {code}: non-finite value ({raw_val}).")
            continue
        if raw_val < 0:
            audit_notes.append(f"Excluded {code}: negative concentration ({raw_val}).")
            continue
        if code not in NAQI_BREAKPOINTS:
            audit_notes.append(f"Excluded {code}: no CPCB NAQI breakpoint table.")
            continue

        if enforce_averaging_windows:
            req_window, min_valid = CPCB_AVERAGING_WINDOWS[code]
            valid_hrs = (averaging_hours or {}).get(code, 0)
            if valid_hrs < min_valid:
                audit_notes.append(
                    f"Excluded {code}: insufficient rolling window ({valid_hrs}/{min_valid}h min for {req_window}h CPCB average; 1h snapshot ineligible)."
                )
                continue

        val = float(raw_val)
        max_bp = NAQI_BREAKPOINTS[code][-1][1]
        sub = calculate_sub_index(code, val)
        if sub is None:
            audit_notes.append(f"Excluded {code} ({val}): outside interpolatable breakpoints.")
            continue
        sub_indices[code] = sub
        if val > max_bp:
            audit_notes.append(
                f"{code} ({val}) exceeds CPCB Severe ceiling ({max_bp}); sub-index capped at 500."
            )

    return _finalize_aqi_from_sub_indices(
        sub_indices,
        audit_notes,
        prefix_note="Calculated per CPCB concentration breakpoints",
    )


def calculate_overall_aqi(
    pollutant_values: Dict[str, Any],
    averaging_hours: Optional[Dict[str, int]] = None,
    enforce_averaging_windows: bool = False,
) -> Tuple[Optional[int], Optional[str], Optional[str], Dict[str, int], str]:
    """
    Convenience concentration-only CPCB NAQI entrypoint.
    Never treats raw values as CPCB sub-indices and never applies legacy CO heuristics.
    """
    return calculate_aqi_from_concentrations(
        concentration_values=pollutant_values,
        averaging_hours=averaging_hours,
        enforce_averaging_windows=enforce_averaging_windows,
        source_semantics=SEMANTICS_CPCB_CONCENTRATION,
    )
