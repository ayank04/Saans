import logging
import math
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Set
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import OperationalError

from app.db.database import get_db
from app.models.schema import MonitoringStation, StationMeasurement, Pollutant
from app.schemas.overview import OverviewSummaryResponse
from app.services.aqi_engine import (
    CONCENTRATION_SEMANTICS,
    SEMANTICS_CPCB_SUBINDEX,
    SUBINDEX_SEMANTICS,
    MixedSemanticsError,
    calculate_aqi_from_concentrations,
    calculate_aqi_from_sub_indices,
    validate_homogeneous_semantics,
)
from app.core.config import settings
from app.services.ingestion_service import evaluate_data_freshness

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/overview", tags=["overview"])

CPCB_RESOURCE_ID = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"


def _normalize_unit_label(unit: str | None) -> str:
    if not unit:
        return ""
    return (
        unit.strip()
        .lower()
        .replace("μ", "u")
        .replace("µ", "u")
        .replace("³", "3")
    )


@router.get("/summary", response_model=OverviewSummaryResponse)
def get_overview_summary(db: Session = Depends(get_db)):
    """
    Retrieve real-time citywide air quality overview summary backed by genuine database observations.

    Adheres strictly to CPCB criteria:
    - Never averages readings with incompatible timestamps or incompatible units.
    - Never silently drops invalid, negative, or non-finite readings; records every exclusion.
    - Calculates overall AQI only when >=3 pollutants are monitored including PM2.5 or PM10.
    - Accurately classifies telemetry freshness (fresh, stale, outdated, unavailable).
    """
    try:
        now = datetime.now(timezone.utc)

        # 1. Active CPCB monitoring station count (strictly isolated from OpenAQ)
        active_stations_count = (
            db.query(MonitoringStation)
            .filter(MonitoringStation.is_active == 1, MonitoringStation.source == "cpcb_datagov")
            .count()
        )
        try:
            openaq_stations_count = (
                db.query(MonitoringStation)
                .filter(MonitoringStation.is_active == 1, MonitoringStation.source == "openaq")
                .count()
            )
            if not isinstance(openaq_stations_count, int):
                openaq_stations_count = 0
        except Exception:
            openaq_stations_count = 0

        # 2. Latest observation timestamp strictly for CPCB ground network
        latest_obs = (
            db.query(func.max(StationMeasurement.observation_timestamp))
            .filter(StationMeasurement.source == "cpcb_datagov")
            .scalar()
        )
        latest_ingest = (
            db.query(func.max(StationMeasurement.ingestion_timestamp))
            .filter(StationMeasurement.source == "cpcb_datagov")
            .scalar()
        )

        if latest_obs is None:
            return OverviewSummaryResponse(
                active_stations_count=active_stations_count,
                reporting_stations_count=0,
                pm25_average=None,
                pm10_average=None,
                citywide_aqi=None,
                aqi_category=None,
                dominant_pollutant=None,
                pollutant_averages={},
                sub_indices={},
                pollutant_units={},
                measurement_semantics=SEMANTICS_CPCB_SUBINDEX,
                source_resource_id=CPCB_RESOURCE_ID,
                latest_observation_time=None,
                latest_ingestion_time=None,
                data_freshness_status="unavailable",
                observation_age_hours=None,
                is_stale=True,
                source_provenance="CPCB / data.gov.in (Resource 3b01bcb8 — Sub-Index Scale)",
                data_classification="measured_subindex",
                can_calculate_aqi=False,
                calculation_notes="No ground observations exist in the database.",
                data_quality_warnings=["No ground observations exist in the database."],
                supplementary_openaq_stations_count=openaq_stations_count,
            )

        # Ensure latest_obs is UTC tz-aware
        if latest_obs.tzinfo is None:
            latest_obs = latest_obs.replace(tzinfo=timezone.utc)
        if latest_ingest and latest_ingest.tzinfo is None:
            latest_ingest = latest_ingest.replace(tzinfo=timezone.utc)

        # 3. Calculate unified 4-tier data freshness
        freshness_status, age_hours, is_stale = evaluate_data_freshness(latest_obs, now=now)

        # 4. Query individual CPCB measurements belonging strictly to the latest observation cycle
        cycle_rows = (
            db.query(
                Pollutant.code,
                StationMeasurement.value,
                StationMeasurement.station_id,
                StationMeasurement.unit,
                StationMeasurement.measurement_semantics,
            )
            .join(Pollutant, StationMeasurement.pollutant_id == Pollutant.id)
            .filter(
                StationMeasurement.observation_timestamp == latest_obs,
                StationMeasurement.source == "cpcb_datagov",
            )
            .all()
        )

        valid_values_by_pol: Dict[str, List[float]] = defaultdict(list)
        reporting_station_ids: Set[int] = set()
        warnings: List[str] = []
        observed_semantics: List[str] = []
        observed_units: List[str] = []
        unit_by_pol: Dict[str, str] = {}

        for row in cycle_rows:
            code, raw_val, station_id, unit = row[0], row[1], row[2], row[3]
            row_sem = row[4] if len(row) > 4 and row[4] else SEMANTICS_CPCB_SUBINDEX

            if raw_val is None or not isinstance(raw_val, (int, float)) or isinstance(raw_val, bool) or not math.isfinite(raw_val):
                warnings.append(f"Excluded non-finite/null {code} reading ({raw_val}) at latest cycle.")
                continue
            val = float(raw_val)
            if val < 0:
                warnings.append(f"Excluded negative {code} reading ({val}) at latest cycle.")
                continue

            observed_semantics.append(row_sem)
            observed_units.append(unit or "")
            valid_values_by_pol[code].append(val)
            if code not in unit_by_pol:
                unit_by_pol[code] = unit or ("aqi_subindex" if row_sem == SEMANTICS_CPCB_SUBINDEX else "")
            if station_id is not None:
                reporting_station_ids.add(station_id)

        reporting_stations_count = len(reporting_station_ids)
        if active_stations_count > 0 and reporting_stations_count < active_stations_count:
            warnings.append(
                f"Partial latest-cycle station coverage: {reporting_stations_count} of {active_stations_count} active stations reported at {latest_obs.isoformat()}."
            )
        if is_stale:
            warnings.append(
                f"Latest ground observations are {freshness_status.upper()} ({age_hours}h old)."
            )

        # Reject mixed semantics (e.g., CPCB sub-indices combined with physical concentrations)
        try:
            resolved_semantics = validate_homogeneous_semantics(observed_semantics, observed_units)
        except MixedSemanticsError as exc:
            err_msg = f"Refused citywide aggregation: {exc}"
            warnings.append(err_msg)
            return OverviewSummaryResponse(
                active_stations_count=active_stations_count,
                reporting_stations_count=reporting_stations_count,
                pm25_average=None,
                pm10_average=None,
                citywide_aqi=None,
                aqi_category=None,
                dominant_pollutant=None,
                pollutant_averages={},
                sub_indices={},
                pollutant_units={},
                measurement_semantics="mixed_rejected",
                source_resource_id=CPCB_RESOURCE_ID,
                latest_observation_time=latest_obs,
                latest_ingestion_time=latest_ingest,
                data_freshness_status=freshness_status,
                observation_age_hours=age_hours,
                is_stale=is_stale,
                source_provenance="CPCB / data.gov.in (Resource 3b01bcb8 — Sub-Index Scale)",
                data_classification="measured_subindex",
                can_calculate_aqi=False,
                calculation_notes=err_msg,
                data_quality_warnings=warnings,
            )

        pollutant_averages: Dict[str, float] = {
            code: round(sum(vals) / len(vals), 2)
            for code, vals in sorted(valid_values_by_pol.items())
        }

        pm25_avg = pollutant_averages.get("PM2.5")
        pm10_avg = pollutant_averages.get("PM10")

        # 5. Route strictly by homogeneous semantics (never double-index cpcb_subindex!)
        if resolved_semantics in SUBINDEX_SEMANTICS:
            aqi_val, aqi_cat, dominant_pol, sub_indices, notes = calculate_aqi_from_sub_indices(
                pollutant_averages,
                source_semantics=resolved_semantics,
            )
            data_class = "measured_subindex"
            provenance = "CPCB / data.gov.in (Resource 3b01bcb8 — Pre-computed Sub-Index Scale)"
        else:
            aqi_val, aqi_cat, dominant_pol, sub_indices, notes = calculate_aqi_from_concentrations(
                pollutant_averages,
                enforce_averaging_windows=False,
                source_semantics=resolved_semantics if resolved_semantics in CONCENTRATION_SEMANTICS else "cpcb_concentration",
            )
            data_class = "measured_concentration"
            provenance = "CPCB / Ground Concentration Network"

        can_calculate = aqi_val is not None
        if warnings:
            notes = f"{notes} Data-quality notices: {' '.join(warnings)}"

        return OverviewSummaryResponse(
            active_stations_count=active_stations_count,
            reporting_stations_count=reporting_stations_count,
            pm25_average=pm25_avg,
            pm10_average=pm10_avg,
            citywide_aqi=aqi_val,
            aqi_category=aqi_cat,
            dominant_pollutant=dominant_pol,
            pollutant_averages=pollutant_averages,
            sub_indices=sub_indices,
            pollutant_units=unit_by_pol,
            measurement_semantics=resolved_semantics,
            source_resource_id=CPCB_RESOURCE_ID if resolved_semantics == SEMANTICS_CPCB_SUBINDEX else None,
            latest_observation_time=latest_obs,
            latest_ingestion_time=latest_ingest,
            data_freshness_status=freshness_status,
            observation_age_hours=age_hours,
            is_stale=is_stale,
            source_provenance=provenance,
            data_classification=data_class,
            can_calculate_aqi=can_calculate,
            calculation_notes=notes,
            data_quality_warnings=warnings,
            supplementary_openaq_stations_count=openaq_stations_count,
        )

    except OperationalError as e:
        logger.error(f"Database operational error in get_overview_summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable."
        )
    except Exception as e:
        logger.error(f"Unexpected error in get_overview_summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate overview summary: {str(e)}"
        )
