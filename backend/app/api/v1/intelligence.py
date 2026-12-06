import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.overview import get_overview_summary
from app.db.database import get_db
from app.services.aqi_engine import (
    CPCB_STANDARDS,
    SEMANTICS_CPCB_SUBINDEX,
    SEMANTICS_DERIVED_CONCENTRATION,
    get_aqi_category,
    sub_index_to_concentration,
)
from app.services.open_meteo_service import get_or_refresh_weather

logger = logging.getLogger(__name__)

intelligence_router = APIRouter(prefix="/intelligence", tags=["intelligence"])
health_router = APIRouter(prefix="/health", tags=["health"])

IST = timezone(timedelta(hours=5, minutes=30))


class IntelligenceFactor(BaseModel):
    id: str
    title: str
    category: str
    severity: str  # "low", "moderate", "high"
    basis: str  # "measured", "modelled", "derived", "rule-based"
    key_metric: str
    summary: str
    details: str


class EnvironmentalAnalysisResponse(BaseModel):
    generated_at: datetime
    observation_timestamp: Optional[datetime] = None
    data_freshness_status: str
    is_stale: bool
    citywide_aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    dominant_pollutant: Optional[str] = None
    measurement_semantics: str = "cpcb_subindex"
    pm25_pm10_ratio: Optional[float] = None
    pm25_pm10_ratio_semantics: Optional[str] = None
    ventilation_coefficient_m2_s: Optional[float] = None
    ventilation_status: str
    diurnal_window: str
    measured_pollutants: Dict[str, float]
    pollutant_units: Dict[str, str] = {}
    weather_context: Dict[str, Any]
    factors: List[IntelligenceFactor]
    methodology_note: str


class PollutantWarning(BaseModel):
    pollutant: str
    observed_value: float
    unit: str
    measurement_semantics: str = "cpcb_subindex"
    sub_index_category: str = "Satisfactory"
    elevated: bool = False
    standard_limit: Optional[float] = None
    ratio_pct: Optional[float] = None
    exceeds_standard: Optional[bool] = None
    health_note: str


class HealthGroupAdvisory(BaseModel):
    group: str
    risk_level: str
    summary: str
    actions: List[str]


class ActivityWindow(BaseModel):
    window: str
    recommendation: str
    tone: str  # "good", "caution", "avoid"
    rationale: str


class HealthAdvisoryResponse(BaseModel):
    generated_at: datetime
    observation_timestamp: Optional[datetime] = None
    data_freshness_status: str
    observation_age_hours: Optional[float] = None
    is_stale: bool
    stale_warning: Optional[str] = None
    citywide_aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    dominant_pollutant: Optional[str] = None
    overall_risk_level: str
    general_advisory: str
    pollutant_warnings: List[PollutantWarning]
    group_advisories: List[HealthGroupAdvisory]
    activity_windows: List[ActivityWindow]
    disclaimer: str


def _get_diurnal_window(dt_utc: datetime) -> Dict[str, str]:
    dt_ist = dt_utc.astimezone(IST)
    hour = dt_ist.hour + dt_ist.minute / 60.0
    if 7.0 <= hour < 10.5:
        return {
            "label": "Morning Commute & Inversion Breakup Window (07:00–10:30 IST)",
            "context": "Morning vehicular activity coincides with shallow post-sunrise boundary layer mixing.",
            "severity": "high",
        }
    elif 10.5 <= hour < 17.0:
        return {
            "label": "Midday Thermal Mixing Window (10:30–17:00 IST)",
            "context": "Solar heating elevates the planetary boundary layer, typically aiding vertical pollutant dispersion.",
            "severity": "low",
        }
    elif 17.0 <= hour < 21.5:
        return {
            "label": "Evening Peak & Cooling Window (17:00–21:30 IST)",
            "context": "Evening traffic peaks occur as surface radiative cooling begins compressing the mixing layer.",
            "severity": "high",
        }
    else:
        return {
            "label": "Nocturnal Stable Boundary Layer Window (21:30–07:00 IST)",
            "context": "Lower nocturnal boundary layer height can trap ground-level emissions near the surface when winds are calm.",
            "severity": "moderate",
        }


@intelligence_router.get("/analysis", response_model=EnvironmentalAnalysisResponse)
async def get_environmental_analysis(db: Session = Depends(get_db)):
    """
    Rule-based environmental intelligence combining measured CPCB ground data
    and modelled Open-Meteo meteorology. Never invents source contribution percentages.
    """
    try:
        summary = get_overview_summary(db)
        weather = await get_or_refresh_weather(db)
        now = datetime.now(timezone.utc)

        summary_sem = getattr(summary, "measurement_semantics", SEMANTICS_CPCB_SUBINDEX)
        pm25 = summary.pm25_average
        pm10 = summary.pm10_average
        pm_ratio: Optional[float] = None
        pm_ratio_semantics: Optional[str] = None
        pm25_conc_est: Optional[float] = None
        pm10_conc_est: Optional[float] = None

        if pm25 is not None and pm10 is not None:
            if summary_sem == SEMANTICS_CPCB_SUBINDEX:
                pm25_conc_est = sub_index_to_concentration("PM2.5", pm25)
                pm10_conc_est = sub_index_to_concentration("PM10", pm10)
                if pm25_conc_est is not None and pm10_conc_est is not None and pm10_conc_est > 0:
                    pm_ratio = round(pm25_conc_est / pm10_conc_est, 2)
                    pm_ratio_semantics = SEMANTICS_DERIVED_CONCENTRATION
            elif pm10 > 0:
                pm_ratio = round(pm25 / pm10, 2)
                pm_ratio_semantics = summary_sem

        # Ventilation coefficient: wind_speed (m/s) * boundary_layer_height (m)
        wind_kmh = weather.get("wind_speed_kmh") if weather.get("available") else None
        blh_m = weather.get("boundary_layer_height_m") if weather.get("available") else None
        vc_m2_s: Optional[float] = None
        vc_status = "Unavailable (requires both wind speed and boundary layer height)"

        if wind_kmh is not None and blh_m is not None:
            wind_ms = float(wind_kmh) / 3.6
            vc_m2_s = round(wind_ms * float(blh_m), 1)
            if vc_m2_s < 2000:
                vc_status = "Poor / Stagnant Accumulation Risk (< 2,000 m²/s)"
            elif vc_m2_s < 6000:
                vc_status = "Moderate Atmospheric Dispersion (2,000–6,000 m²/s)"
            else:
                vc_status = "Good Vertical & Horizontal Ventilation (> 6,000 m²/s)"

        diurnal = _get_diurnal_window(now)
        factors: List[IntelligenceFactor] = []

        # Factor 1: Measured Dominant Pollutant (strictly respecting sub-index vs concentration semantics)
        if summary.dominant_pollutant:
            dom_code = summary.dominant_pollutant
            dom_val = summary.pollutant_averages.get(dom_code)
            dom_sub = summary.sub_indices.get(dom_code)

            if summary_sem == SEMANTICS_CPCB_SUBINDEX:
                tier_label = summary.aqi_category or (get_aqi_category(dom_sub) if dom_sub is not None else "Measured")
                sev = "high" if (dom_sub is not None and dom_sub > 100) else "moderate"
                factors.append(
                    IntelligenceFactor(
                        id="dominant-pollutant",
                        title=f"Primary Measured Driver: {dom_code}",
                        category="Measured CPCB Sub-Index",
                        severity=sev,
                        basis="measured",
                        key_metric=f"Sub-Index {dom_sub} ({tier_label})" if dom_sub is not None else "N/A",
                        summary=(
                            f"{dom_code} holds the highest citywide CPCB pollutant sub-index "
                            f"({dom_val} mean on 0–500 scale, {tier_label}) across {summary.reporting_stations_count} reporting Bengaluru stations."
                        ),
                        details=(
                            "Aggregated strictly from CPCB data.gov.in resource 3b01bcb8 pre-computed 0–500 pollutant sub-indices; "
                            "not compared against physical NAAQS µg/m³/mg/m³ limits."
                        ),
                    )
                )
            else:
                std_info = CPCB_STANDARDS.get(dom_code, {})
                std_limit = std_info.get("limit")
                std_unit = std_info.get("unit", "µg/m³")
                sev = "high" if (dom_val and std_limit and dom_val > std_limit) else "moderate"
                ratio_text = ""
                if dom_val is not None and std_limit:
                    pct = round((dom_val / std_limit) * 100, 1)
                    ratio_text = f" ({pct}% of CPCB {std_info.get('averaging', '24h')} limit of {std_limit} {std_unit})"
                factors.append(
                    IntelligenceFactor(
                        id="dominant-pollutant",
                        title=f"Primary Measured Driver: {dom_code}",
                        category="Measured Telemetry",
                        severity=sev,
                        basis="measured",
                        key_metric=f"{dom_val} {std_unit}" if dom_val is not None else "N/A",
                        summary=f"{dom_code} is currently driving the highest NAQI sub-index across {summary.reporting_stations_count} reporting Bengaluru stations{ratio_text}.",
                        details="Derived strictly from physical ground concentration measurements in the latest observation cycle.",
                    )
                )

        # Factor 2: Particulate Fractionation (explicitly labeled when derived from sub-indices)
        if pm_ratio is not None:
            if pm_ratio >= 0.6:
                interp = "Fine particulate dominance (derived PM2.5/PM10 >= 0.60), commonly associated with combustion aerosols, exhaust, and secondary particulates rather than coarse dust alone."
                sev = "high" if ((pm25_conc_est or 0) > 60) else "moderate"
            elif pm_ratio <= 0.45:
                interp = "Coarse particulate dominance (derived PM2.5/PM10 <= 0.45), typically indicating significant contribution from road dust resuspension, soil, or construction activities."
                sev = "high" if ((pm10_conc_est or 0) > 100) else "moderate"
            else:
                interp = "Balanced fine-to-coarse particulate ratio (0.45–0.60), suggesting a mix of combustion aerosols and resuspended surface dust."
                sev = "moderate"

            detail_txt = (
                f"Estimated via CPCB breakpoint inversion from citywide sub-indices "
                f"(PM2.5 sub-index {pm25} ≈ {pm25_conc_est} µg/m³ derived; PM10 sub-index {pm10} ≈ {pm10_conc_est} µg/m³ derived; "
                f"measurement_semantics: derived_concentration, not direct gravimetric measurements)."
                if pm_ratio_semantics == SEMANTICS_DERIVED_CONCENTRATION
                else f"Calculated from physical concentrations: PM2.5 = {pm25} µg/m³ and PM10 = {pm10} µg/m³."
            )

            factors.append(
                IntelligenceFactor(
                    id="particulate-ratio",
                    title="Derived Fine-to-Coarse Particulate Ratio (PM2.5 / PM10)",
                    category="Particulate Signature (Derived)",
                    severity=sev,
                    basis="derived",
                    key_metric=f"Ratio {pm_ratio:.2f}",
                    summary=interp,
                    details=detail_txt,
                )
            )

        # Factor 3: Physical Ventilation & Dispersion
        if vc_m2_s is not None:
            vc_sev = "high" if vc_m2_s < 2000 else ("moderate" if vc_m2_s < 6000 else "low")
            factors.append(
                IntelligenceFactor(
                    id="ventilation-coefficient",
                    title="Atmospheric Ventilation & Dispersion Capacity",
                    category="Meteorology",
                    severity=vc_sev,
                    basis="derived",
                    key_metric=f"{vc_m2_s:,.0f} m²/s",
                    summary=f"{vc_status}. Computed from wind speed ({wind_kmh} km/h = {float(wind_kmh)/3.6:.2f} m/s) × planetary boundary layer height ({blh_m} m).",
                    details="Meteorological variables sourced from Open-Meteo model analysis (modelled data, not ground anemometer measurements).",
                )
            )
        elif weather.get("available"):
            factors.append(
                IntelligenceFactor(
                    id="wind-context",
                    title="Surface Wind & Boundary Conditions",
                    category="Meteorology",
                    severity="moderate" if (wind_kmh is not None and wind_kmh < 6) else "low",
                    basis="modelled",
                    key_metric=f"{wind_kmh} km/h" if wind_kmh is not None else "N/A",
                    summary=f"Surface wind speed is {wind_kmh} km/h from {weather.get('wind_direction_deg')}° with {weather.get('relative_humidity_pct')}% RH at {weather.get('temperature_c')}°C.",
                    details="Boundary layer height unavailable for full ventilation coefficient calculation.",
                )
            )

        # Factor 4: Diurnal Time-of-Day Pattern
        factors.append(
            IntelligenceFactor(
                id="diurnal-window",
                title=diurnal["label"],
                category="Diurnal Cycle",
                severity=diurnal["severity"],
                basis="rule-based",
                key_metric=now.astimezone(IST).strftime("%H:%M IST"),
                summary=diurnal["context"],
                details="Rule-based interpretation of Bengaluru's typical diurnal traffic and thermal boundary-layer cycle. Does not imply real-time traffic counts.",
            )
        )

        return EnvironmentalAnalysisResponse(
            generated_at=now,
            observation_timestamp=summary.latest_observation_time,
            data_freshness_status=summary.data_freshness_status,
            is_stale=summary.is_stale,
            citywide_aqi=summary.citywide_aqi,
            aqi_category=summary.aqi_category,
            dominant_pollutant=summary.dominant_pollutant,
            measurement_semantics=summary_sem,
            pm25_pm10_ratio=pm_ratio,
            pm25_pm10_ratio_semantics=pm_ratio_semantics,
            ventilation_coefficient_m2_s=vc_m2_s,
            ventilation_status=vc_status,
            diurnal_window=diurnal["label"],
            measured_pollutants=summary.pollutant_averages,
            pollutant_units=getattr(summary, "pollutant_units", {}),
            weather_context=weather,
            factors=factors,
            methodology_note=(
                "Rule-based physical interpretation combining CPCB data.gov.in resource 3b01bcb8 pre-computed pollutant sub-indices "
                "(0–500 scale) with modelled Open-Meteo meteorology. Any derived physical particulate ratios are computed via CPCB breakpoint inversion "
                "and tagged as derived_concentration. No speculative source contribution percentages are fabricated."
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in environmental analysis: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute environmental analysis: {str(e)}",
        )


@health_router.get("/advisories", response_model=HealthAdvisoryResponse)
async def get_health_advisories(db: Session = Depends(get_db)):
    """
    Dynamic public health advisories calibrated to CPCB NAQI categories and measured concentrations.
    Prominent staleness flagging when observations are delayed or outdated.
    """
    try:
        summary = get_overview_summary(db)
        now = datetime.now(timezone.utc)

        cat = summary.aqi_category or "Unavailable"
        aqi = summary.citywide_aqi

        # Map CPCB category to public health guidance
        category_guidance = {
            "Good": (
                "Low",
                "Minimal health impact. Ambient air quality is satisfactory for normal outdoor activities across Bengaluru.",
            ),
            "Satisfactory": (
                "Low-Moderate",
                "Minor breathing discomfort may occur for unusually sensitive individuals; safe for general outdoor activity.",
            ),
            "Moderate": (
                "Moderate",
                "Breathing discomfort may occur for people with asthma, lung or heart conditions, children, and older adults.",
            ),
            "Poor": (
                "High",
                "Prolonged exposure can cause breathing discomfort to most people and significant distress to sensitive groups.",
            ),
            "Very Poor": (
                "Very High",
                "Respiratory illness risk increases on prolonged exposure. Sensitive groups should remain indoors where possible.",
            ),
            "Severe": (
                "Severe",
                "Affects healthy individuals and poses serious risks to people with existing cardiopulmonary conditions. Avoid outdoor exertion.",
            ),
        }

        risk_level, general_adv = category_guidance.get(
            cat,
            (
                "Unknown",
                "Insufficient recent ground-station parameters to compute a validated CPCB AQI category. Check individual pollutant readings below.",
            ),
        )

        # Pollutant-specific threshold warnings
        warnings: List[PollutantWarning] = []
        summary_sem = getattr(summary, "measurement_semantics", SEMANTICS_CPCB_SUBINDEX)
        pollutant_health_notes = {
            "PM2.5": "Fine particles penetrate deep into alveoli and bloodstream; elevated levels increase respiratory irritation.",
            "PM10": "Coarse dust irritates upper airways, eyes, and throat, especially near traffic and construction corridors.",
            "NO2": "Traffic-linked nitrogen dioxide can inflame airways and worsen asthma symptoms.",
            "SO2": "Sulphur dioxide can cause bronchoconstriction in sensitive individuals.",
            "O3": "Ground-level ozone irritates airways during midday sunlight; limit strenuous exertion if elevated.",
            "NH3": "Ammonia irritates mucous membranes at high levels.",
            "CO": "Carbon monoxide reduces oxygen delivery in the bloodstream; monitored on the CPCB 0–500 AQI scale.",
        }

        for code, val in summary.pollutant_averages.items():
            if summary_sem == SEMANTICS_CPCB_SUBINDEX:
                sub_cat = get_aqi_category(val)
                warnings.append(
                    PollutantWarning(
                        pollutant=code,
                        observed_value=val,
                        unit="aqi_subindex",
                        measurement_semantics=SEMANTICS_CPCB_SUBINDEX,
                        sub_index_category=sub_cat,
                        elevated=round(val) > 100,
                        standard_limit=None,
                        ratio_pct=None,
                        exceeds_standard=None,
                        health_note=(
                            f"CPCB Sub-Index {round(val)} ({sub_cat}). "
                            + pollutant_health_notes.get(code, "Monitored under CPCB NAQI guidelines.")
                        ),
                    )
                )
            else:
                std = CPCB_STANDARDS.get(code)
                if not std:
                    continue
                limit = std["limit"]
                ratio_pct = round((val / limit) * 100.0, 1)
                sub_cat = get_aqi_category(summary.sub_indices.get(code, 0))
                warnings.append(
                    PollutantWarning(
                        pollutant=code,
                        observed_value=val,
                        unit=std["unit"],
                        measurement_semantics=summary_sem,
                        sub_index_category=sub_cat,
                        elevated=val > limit,
                        standard_limit=limit,
                        ratio_pct=ratio_pct,
                        exceeds_standard=val > limit,
                        health_note=pollutant_health_notes.get(code, "Monitored under CPCB NAAQS guidelines."),
                    )
                )
        warnings.sort(key=lambda w: w.observed_value, reverse=True)

        # Group advisories dynamically scaled to AQI category
        is_elevated = cat in ("Moderate", "Poor", "Very Poor", "Severe")
        is_severe_tier = cat in ("Poor", "Very Poor", "Severe")

        group_advisories = [
            HealthGroupAdvisory(
                group="Respiratory & Cardiac Sensitive Groups",
                risk_level="High" if is_severe_tier else ("Moderate" if is_elevated else "Low"),
                summary=(
                    "Individuals with asthma, COPD, or cardiovascular disease should minimize prolonged roadside exertion."
                    if is_elevated
                    else "Normal routines are generally safe; keep rescue inhalers accessible as a standard precaution."
                ),
                actions=[
                    "Prefer indoor or low-traffic park exercise over major arterial corridors." if is_elevated else "Normal outdoor activity acceptable.",
                    "Keep prescribed asthma/cardiac medications accessible when commuting." if is_elevated else "Monitor local station updates before prolonged runs.",
                    "Consider a properly fitted N95/FFP2 respirator in congested traffic zones." if is_severe_tier else "Avoid idling behind heavy diesel vehicles.",
                ],
            ),
            HealthGroupAdvisory(
                group="Children & Older Adults",
                risk_level="High" if is_severe_tier else ("Moderate" if is_elevated else "Low"),
                summary=(
                    "Developing lungs and older adults experience higher dose-per-bodyweight inhalation during elevated particulate episodes."
                    if is_elevated
                    else "Outdoor school play and morning walks are generally safe under current conditions."
                ),
                actions=[
                    "Schedule outdoor play during midday mixing hours rather than peak rush hours." if is_elevated else "Routine outdoor recreation is appropriate.",
                    "Ensure indoor classrooms/living spaces stay ventilated when ambient AQI drops." if is_elevated else "Maintain normal indoor ventilation.",
                ],
            ),
            HealthGroupAdvisory(
                group="Outdoor Commuters & Cyclists",
                risk_level="High" if is_severe_tier else ("Moderate" if is_elevated else "Low"),
                summary=(
                    "Deep breathing during active commuting increases particulate deposition along high-traffic corridors."
                    if is_elevated
                    else "Active commuting carries low particulate risk under current measured conditions."
                ),
                actions=[
                    "Choose interior residential streets over heavy arterial ring roads where practical.",
                    "Reduce vigorous sprint/cardio intensity if PM2.5 sub-index exceeds 100 (Moderate+)." if (summary.sub_indices.get("PM2.5") or 0) > 100 else "Moderate outdoor cardio is safe.",
                ],
            ),
            HealthGroupAdvisory(
                group="General Public",
                risk_level="Moderate" if is_severe_tier else "Low",
                summary=general_adv,
                actions=[
                    "Check station-level telemetry near your neighborhood before prolonged outdoor exertion.",
                    "Report visible open waste burning via the Citizen Reports portal to aid local awareness.",
                ],
            ),
        ]

        # Dynamic outdoor activity windows (general diurnal dispersion pattern + current AQI context)
        activity_windows = [
            ActivityWindow(
                window="07:30 – 10:30 IST (Morning Commute)",
                recommendation="Caution Near Roads" if is_elevated else "Normal Activity",
                tone="avoid" if is_severe_tier else ("caution" if is_elevated else "good"),
                rationale="Morning traffic coincides with shallow post-sunrise boundary layer mixing.",
            ),
            ActivityWindow(
                window="12:00 – 16:30 IST (Midday Mixing)",
                recommendation="Preferred Outdoor Window" if not is_severe_tier else "Light Activity Only",
                tone="caution" if is_severe_tier else "good",
                rationale="Peak daytime solar heating generally increases vertical atmospheric mixing height.",
            ),
            ActivityWindow(
                window="18:30 – 21:30 IST (Evening Rush)",
                recommendation="Limit Heavy Exertion" if is_elevated else "Normal Caution",
                tone="avoid" if is_severe_tier else ("caution" if is_elevated else "good"),
                rationale="Evening congestion coincides with nocturnal cooling and boundary-layer compression.",
            ),
        ]

        stale_warning = None
        if summary.data_freshness_status == "unavailable":
            stale_warning = "No live ground observations are currently available in the database."
        elif summary.is_stale:
            stale_warning = (
                f"Advisory is based on {summary.data_freshness_status.upper()} CPCB observations "
                f"({summary.observation_age_hours} hours old). Current ambient conditions may differ."
            )

        return HealthAdvisoryResponse(
            generated_at=now,
            observation_timestamp=summary.latest_observation_time,
            data_freshness_status=summary.data_freshness_status,
            observation_age_hours=summary.observation_age_hours,
            is_stale=summary.is_stale,
            stale_warning=stale_warning,
            citywide_aqi=aqi,
            aqi_category=cat,
            dominant_pollutant=summary.dominant_pollutant,
            overall_risk_level=risk_level,
            general_advisory=general_adv,
            pollutant_warnings=warnings,
            group_advisories=group_advisories,
            activity_windows=activity_windows,
            disclaimer=(
                "Informational public health guidance aligned with CPCB NAQI categories. "
                "Does not constitute medical advice or personalized clinical diagnosis."
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating health advisories: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate health advisories: {str(e)}",
        )
