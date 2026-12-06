import logging
import math
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy import or_, func

from app.core.config import settings
from app.db.database import get_db
from app.ingestion.normalizers.openaq import evaluate_openaq_unit_warning
from app.models.schema import MonitoringStation, StationMeasurement, Pollutant
from app.schemas.station import PollutantReading, StationResponse, StationListResponse
from app.schemas.timeseries import TimeseriesResponse, TimeseriesDataPoint
from app.services.aqi_engine import (
    CONCENTRATION_SEMANTICS,
    SEMANTICS_CPCB_SUBINDEX,
    SUBINDEX_SEMANTICS,
    MixedSemanticsError,
    calculate_aqi_from_concentrations,
    calculate_aqi_from_sub_indices,
    validate_homogeneous_semantics,
)
from app.services.geo_utils import extract_coordinates
from app.services.ingestion_service import evaluate_data_freshness

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/stations", tags=["stations"])
CPCB_RESOURCE_ID = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"


def _evaluate_freshness(obs_time: Optional[datetime]) -> Tuple[str, Optional[float], bool]:
    return evaluate_data_freshness(obs_time)


def _normalize_station_name(name: Optional[str]) -> str:
    if not name:
        return ""
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in name).split())


def _is_openaq_reference_mirror(name: str, provider: Optional[str]) -> bool:
    prov_upper = (provider or "").strip().upper()
    name_upper = (name or "").strip().upper()
    return (
        prov_upper in ("CPCB", "KSPCB")
        or "- CPCB" in name_upper
        or "- KSPCB" in name_upper
    )


def _find_mirrored_primary_station(
    openaq_station: MonitoringStation,
    openaq_lat: Optional[float],
    openaq_lon: Optional[float],
    primary_stations: Optional[List[MonitoringStation]],
) -> Optional[str]:
    if not primary_stations:
        return None
    norm_oaq = _normalize_station_name(openaq_station.name)
    for primary in primary_stations:
        if getattr(primary, "source", None) != "cpcb_datagov":
            continue
        prim_id = getattr(primary, "external_id", None)
        if not isinstance(prim_id, str):
            continue
        if norm_oaq and _normalize_station_name(getattr(primary, "name", None)) == norm_oaq:
            return prim_id
        p_lon, p_lat = extract_coordinates(getattr(primary, "location", None))
        if (
            openaq_lat is not None
            and openaq_lon is not None
            and p_lat is not None
            and p_lon is not None
            and abs(openaq_lat - p_lat) <= 0.002
            and abs(openaq_lon - p_lon) <= 0.002
        ):
            return prim_id
    return None


def _get_primary_cpcb_stations(db: Session) -> List[MonitoringStation]:
    """Fetch active primary CPCB stations safely to detect co-located OpenAQ reference mirrors."""
    try:
        cand = (
            db.query(MonitoringStation)
            .filter(MonitoringStation.is_active == 1, MonitoringStation.source == "cpcb_datagov")
            .all()
        )
        if isinstance(cand, list):
            return [
                p
                for p in cand
                if getattr(p, "source", None) == "cpcb_datagov"
                and isinstance(getattr(p, "external_id", None), str)
            ]
    except Exception:
        pass
    return []


def _extract_latest_station_pollutants(
    meas_records: List[Tuple[StationMeasurement, str]]
) -> Tuple[Dict[int, Dict[str, PollutantReading]], Dict[int, List[str]]]:
    """
    Pick the latest valid observation per pollutant per station without silently ignoring
    negative/non-finite readings, preserving original measurement semantics and units,
    and evaluating per-sensor freshness and unit anomalies.
    """
    measurements_by_station: Dict[int, Dict[str, PollutantReading]] = defaultdict(dict)
    warnings_by_station: Dict[int, List[str]] = defaultdict(list)

    for meas, poll_code in meas_records:
        if poll_code in measurements_by_station[meas.station_id]:
            continue

        val = meas.value
        if val is None or not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
            warnings_by_station[meas.station_id].append(
                f"Excluded non-finite/null {poll_code} reading ({val})."
            )
            continue
        if val < 0:
            warnings_by_station[meas.station_id].append(
                f"Excluded negative {poll_code} reading ({val})."
            )
            continue

        row_sem = getattr(meas, "measurement_semantics", None) or (
            "openaq_concentration" if meas.source == "openaq" else SEMANTICS_CPCB_SUBINDEX
        )
        res_id = getattr(meas, "source_resource_id", None) or (
            CPCB_RESOURCE_ID if row_sem == SEMANTICS_CPCB_SUBINDEX else None
        )
        unit = meas.unit or ("aqi_subindex" if row_sem == SEMANTICS_CPCB_SUBINDEX else "")
        sensor_id = getattr(meas, "source_sensor_id", None)

        p_freshness, p_age_hours, p_is_stale = _evaluate_freshness(meas.observation_timestamp)
        unit_warn = (
            evaluate_openaq_unit_warning(poll_code, float(val), unit, sensor_id=sensor_id)
            if meas.source == "openaq"
            else None
        )
        if unit_warn:
            warnings_by_station[meas.station_id].append(unit_warn)

        measurements_by_station[meas.station_id][poll_code] = PollutantReading(
            code=poll_code,
            value=float(val),
            unit=unit,
            measurement_semantics=row_sem,
            source_resource_id=res_id,
            sensor_id=sensor_id,
            provider=getattr(meas, "source_provider", None),
            observation_timestamp=meas.observation_timestamp,
            data_freshness_status=p_freshness,
            observation_age_hours=p_age_hours,
            is_stale=p_is_stale,
            unit_warning=unit_warn,
        )

    return measurements_by_station, warnings_by_station


def _build_station_response(
    s: MonitoringStation,
    pollutants: Dict[str, PollutantReading],
    extra_warnings: Optional[List[str]] = None,
    primary_stations: Optional[List[MonitoringStation]] = None,
) -> StationResponse:
    """Construct a StationResponse with validated semantics-aware NAQI calculation and per-sensor freshness audit."""
    lon, lat = extract_coordinates(s.location)

    latest_obs_time = None
    if pollutants:
        latest_obs_time = max(p.observation_timestamp for p in pollutants.values())
    elif s.updated_at:
        latest_obs_time = s.updated_at

    freshness_status, age_hours, is_stale = _evaluate_freshness(
        latest_obs_time if pollutants else None
    )

    warnings: List[str] = list(extra_warnings or [])
    if is_stale and latest_obs_time and pollutants:
        warnings.append(
            f"Station observations are {freshness_status.upper()} ({age_hours}h old)."
        )

    if pollutants and latest_obs_time:
        ref_dt_check = latest_obs_time if latest_obs_time.tzinfo else latest_obs_time.replace(tzinfo=timezone.utc)
        for code, reading in pollutants.items():
            r_dt = (
                reading.observation_timestamp
                if reading.observation_timestamp.tzinfo
                else reading.observation_timestamp.replace(tzinfo=timezone.utc)
            )
            lag_hours = (ref_dt_check - r_dt).total_seconds() / 3600.0
            if lag_hours > 24.0:
                warnings.append(
                    f"Per-sensor staleness: {code} ({r_dt.isoformat()}, {reading.observation_age_hours}h old, {(reading.data_freshness_status or 'stale').upper()}) lags >24h behind newest station sensor."
                )

    # Only compute NAQI across readings within 24h of the station's latest reading
    aqi_val = None
    aqi_cat = None
    dom_pol = None
    aqi_notes = "No pollutant measurements available."
    can_calc = False
    is_openaq = (s.source == "openaq")
    resolved_sem = "openaq_concentration" if is_openaq else SEMANTICS_CPCB_SUBINDEX
    res_id: Optional[str] = None if is_openaq else CPCB_RESOURCE_ID
    provider_name: Optional[str] = getattr(s, "provider", None)
    loc_id_str: Optional[str] = (
        s.external_id.replace("openaq_", "", 1)
        if is_openaq and s.external_id.startswith("openaq_")
        else None
    )
    openaq_station_type: Optional[str] = None
    mirrors_station_id: Optional[str] = None
    station_provenance_note: Optional[str] = None

    if is_openaq:
        if not provider_name and pollutants:
            first_providers = [r.provider for r in pollutants.values() if r.provider]
            provider_name = first_providers[0] if first_providers else "OpenAQ"
        if _is_openaq_reference_mirror(s.name, provider_name):
            openaq_station_type = "reference_mirror"
            mirrors_station_id = _find_mirrored_primary_station(s, lat, lon, primary_stations)
            if mirrors_station_id:
                station_provenance_note = (
                    f"CPCB/KSPCB reference station mirrored via OpenAQ; shares physical site with primary CPCB feed '{mirrors_station_id}' (disclosed mirror, not an independent site)."
                )
            else:
                station_provenance_note = (
                    "CPCB/KSPCB reference station exposed via OpenAQ physical feed (not present in active primary data.gov.in subset)."
                )
        else:
            openaq_station_type = "community_monitor"
            station_provenance_note = (
                f"Independent {provider_name or 'partner'} community monitor via OpenAQ v3 (lower-cost optical/partner sensor; excluded from CPCB NAQI)."
            )
    else:
        station_provenance_note = "Primary CPCB / data.gov.in regulatory station (0–500 NAQI sub-index scale)."

    if pollutants and latest_obs_time:
        if not provider_name:
            first_providers = [r.provider for r in pollutants.values() if r.provider]
            provider_name = first_providers[0] if first_providers else ("CPCB / KSPCB" if not is_openaq else "OpenAQ")

        first_res_ids = [r.source_resource_id for r in pollutants.values() if r.source_resource_id]
        res_id = first_res_ids[0] if first_res_ids else (CPCB_RESOURCE_ID if not is_openaq else None)

        if is_openaq:
            # Never convert OpenAQ physical concentrations into CPCB sub-indices or include in CPCB citywide AQI
            aqi_notes = (
                "Supplementary OpenAQ physical concentration monitor; excluded from CPCB citywide NAQI "
                "calculation and sub-index conversion."
            )
            if warnings:
                aqi_notes = f"{aqi_notes} {' '.join(warnings)}"
        else:
            ref_dt = latest_obs_time if latest_obs_time.tzinfo else latest_obs_time.replace(tzinfo=timezone.utc)
            comparable_vals: Dict[str, float] = {}
            comparable_sem: Dict[str, str] = {}
            comparable_units: List[str] = []
            for code, reading in pollutants.items():
                r_dt = (
                    reading.observation_timestamp
                    if reading.observation_timestamp.tzinfo
                    else reading.observation_timestamp.replace(tzinfo=timezone.utc)
                )
                if abs((ref_dt - r_dt).total_seconds()) <= 86400:
                    comparable_vals[code] = reading.value
                    comparable_sem[code] = reading.measurement_semantics
                    comparable_units.append(reading.unit)
                else:
                    warnings.append(
                        f"Excluded {code} ({r_dt.isoformat()}) from NAQI: >24h older than latest parameter ({ref_dt.isoformat()})."
                    )

            try:
                resolved_sem = validate_homogeneous_semantics(comparable_sem.values(), comparable_units)
                if resolved_sem in SUBINDEX_SEMANTICS:
                    aqi_val, aqi_cat, dom_pol, _, aqi_notes = calculate_aqi_from_sub_indices(
                        comparable_vals,
                        semantics_by_pollutant=comparable_sem,
                        source_semantics=resolved_sem,
                    )
                else:
                    aqi_val, aqi_cat, dom_pol, _, aqi_notes = calculate_aqi_from_concentrations(
                        comparable_vals,
                        enforce_averaging_windows=False,
                        semantics_by_pollutant=comparable_sem,
                        source_semantics=resolved_sem,
                    )
            except MixedSemanticsError as exc:
                resolved_sem = "mixed_rejected"
                aqi_notes = f"Refused station AQI calculation: {exc}"
                warnings.append(aqi_notes)

            can_calc = aqi_val is not None
            if warnings and resolved_sem != "mixed_rejected":
                aqi_notes = f"{aqi_notes} {' '.join(warnings)}"

    return StationResponse(
        id=s.external_id,
        name=s.name,
        source=s.source,
        provider=provider_name,
        source_location_id=loc_id_str,
        openaq_station_type=openaq_station_type,
        mirrors_station_id=mirrors_station_id,
        station_provenance_note=station_provenance_note,
        measurement_semantics=resolved_sem,
        source_resource_id=res_id,
        latitude=lat,
        longitude=lon,
        pollutants=pollutants,
        aqi=aqi_val,
        aqi_category=aqi_cat,
        dominant_pollutant=dom_pol,
        can_calculate_aqi=can_calc,
        aqi_notes=aqi_notes,
        last_updated=latest_obs_time,
        data_freshness_status=freshness_status,
        observation_age_hours=age_hours,
        is_stale=is_stale,
        data_quality_warnings=warnings,
        is_active=bool(s.is_active),
        is_live=True,
    )


@router.get("", response_model=StationListResponse)
def get_stations(
    limit: int = Query(50, ge=1, le=200, description="Maximum number of stations to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    source: Optional[str] = Query(None, description="Optional source filter (e.g. cpcb_datagov, openaq)"),
    db: Session = Depends(get_db)
):
    """
    Retrieve live monitoring stations with their latest pollutant observations.

    Returns persisted real records from the database. OpenAQ supplementary stations
    preserve original physical concentration units without CPCB sub-index conversion.
    """
    try:
        station_filters = [MonitoringStation.is_active == 1]
        if source:
            station_filters.append(MonitoringStation.source == source.strip().lower())
        base_q = db.query(MonitoringStation).filter(*station_filters)

        total = base_q.count()
        if total == 0:
            return StationListResponse(total=0, stations=[], is_live=True)

        stations_query = (
            base_q.order_by(MonitoringStation.id)
            .offset(offset)
            .limit(limit)
            .all()
        )

        station_ids = [s.id for s in stations_query]

        measurements_by_station: Dict[int, Dict[str, PollutantReading]] = defaultdict(dict)
        warnings_by_station: Dict[int, List[str]] = defaultdict(list)
        if station_ids:
            meas_records = (
                db.query(StationMeasurement, Pollutant.code)
                .join(Pollutant, StationMeasurement.pollutant_id == Pollutant.id)
                .filter(StationMeasurement.station_id.in_(station_ids))
                .order_by(StationMeasurement.observation_timestamp.desc())
                .all()
            )
            measurements_by_station, warnings_by_station = _extract_latest_station_pollutants(meas_records)

        primary_stations: List[MonitoringStation] = [
            st for st in stations_query if getattr(st, "source", None) == "cpcb_datagov"
        ]
        if any(getattr(st, "source", None) == "openaq" for st in stations_query) and not primary_stations:
            primary_stations = _get_primary_cpcb_stations(db)

        station_responses: List[StationResponse] = []
        for s in stations_query:
            pollutants = measurements_by_station.get(s.id, {})
            station_responses.append(
                _build_station_response(
                    s,
                    pollutants,
                    warnings_by_station.get(s.id),
                    primary_stations=primary_stations,
                )
            )

        cpcb_count = sum(1 for st in station_responses if st.source != "openaq")
        openaq_count = sum(1 for st in station_responses if st.source == "openaq")
        openaq_ref_mirror_count = sum(
            1 for st in station_responses if st.source == "openaq" and st.openaq_station_type == "reference_mirror"
        )
        openaq_overlap_count = sum(
            1 for st in station_responses if st.source == "openaq" and st.mirrors_station_id is not None
        )
        openaq_comm_count = sum(
            1 for st in station_responses if st.source == "openaq" and st.openaq_station_type == "community_monitor"
        )
        distinct_physical_count = cpcb_count + max(0, openaq_count - openaq_overlap_count)

        from app.services.ingestion_service import get_freshness_status
        freshness = get_freshness_status(db)

        return StationListResponse(
            total=total,
            stations=station_responses,
            source=source or ("all" if openaq_count > 0 else "cpcb_datagov"),
            cpcb_count=cpcb_count,
            openaq_count=openaq_count,
            openaq_reference_mirror_count=openaq_ref_mirror_count,
            openaq_overlaps_primary_count=openaq_overlap_count,
            openaq_community_count=openaq_comm_count,
            distinct_physical_stations_count=distinct_physical_count,
            measurement_semantics=SEMANTICS_CPCB_SUBINDEX if openaq_count == 0 else "mixed_isolated_by_station",
            source_resource_id=CPCB_RESOURCE_ID,
            is_live=True,
            latest_ingestion_time=freshness.get("latest_ingestion_time"),
            latest_observation_time=freshness.get("latest_observation_time"),
            data_freshness_status=freshness.get("freshness_status", "fresh"),
            is_stale=freshness.get("is_stale", False)
        )

    except OperationalError as e:
        logger.error(f"Database operational error in get_stations: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable. Real-time air quality observations cannot be loaded."
        )
    except SQLAlchemyError as e:
        logger.error(f"Database query error in get_stations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error querying monitoring stations."
        )


@router.get("/timeseries", response_model=TimeseriesResponse)
def get_station_timeseries(
    pollutant: Optional[str] = Query(None, description="Pollutant parameter code (e.g. PM2.5, PM10, NO2)"),
    station_id: Optional[str] = Query(None, description="Optional station external ID or internal ID"),
    start_time: Optional[datetime] = Query(None, description="ISO format start datetime (UTC)"),
    end_time: Optional[datetime] = Query(None, description="ISO format end datetime (UTC)"),
    hours: int = Query(24, ge=1, le=720, description="Lookback window in hours when start_time is omitted"),
    aggregate: str = Query("hourly", description="Aggregation mode: 'hourly' or 'raw'"),
    source: Optional[str] = Query(None, description="Optional source filter; defaults to cpcb_datagov for citywide curves"),
    db: Session = Depends(get_db)
):
    """
    Retrieve historical ground measurement timeseries.

    Never fabricates missing observations. Filters out negative/non-finite records with
    explicit audit notices and converts CPCB CO sub-indices (>10) to mg/m³ equivalents.
    """
    try:
        now = datetime.now(timezone.utc)

        # 1. Resolve temporal window
        if end_time is None:
            resolved_end = now
        else:
            resolved_end = end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)

        if start_time is None:
            resolved_start = resolved_end - timedelta(hours=hours)
        else:
            resolved_start = start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)

        if resolved_start > resolved_end:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start_time cannot be greater than end_time."
            )

        # 2. Resolve optional station
        resolved_station_int_id = None
        resolved_station_name = None

        if station_id:
            filter_cond = [MonitoringStation.external_id == station_id]
            if station_id.isdigit():
                filter_cond.append(MonitoringStation.id == int(station_id))
            station_record = db.query(MonitoringStation).filter(or_(*filter_cond)).first()
            if not station_record:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Monitoring station '{station_id}' not found."
                )
            resolved_station_int_id = station_record.id
            resolved_station_name = station_record.name

        # 3. Query records (keep citywide default strictly on CPCB sub-indices when no station/source is given)
        start_filters = [StationMeasurement.observation_timestamp >= resolved_start]
        if not resolved_station_int_id:
            target_source = source.strip().lower() if source else "cpcb_datagov"
            start_filters.append(StationMeasurement.source == target_source)

        query = (
            db.query(
                StationMeasurement.observation_timestamp,
                Pollutant.code,
                StationMeasurement.unit,
                StationMeasurement.value,
                StationMeasurement.measurement_semantics,
            )
            .join(Pollutant, StationMeasurement.pollutant_id == Pollutant.id)
            .filter(*start_filters)
            .filter(StationMeasurement.observation_timestamp <= resolved_end)
        )

        if resolved_station_int_id:
            query = query.filter(StationMeasurement.station_id == resolved_station_int_id)

        if pollutant:
            query = query.filter(func.upper(Pollutant.code) == pollutant.strip().upper())

        query = query.order_by(StationMeasurement.observation_timestamp.asc())
        raw_records = query.all()

        valid_records: List[Tuple[datetime, str, str, str, float]] = []
        excluded_count = 0
        row_semantics_list: List[str] = []
        row_units_list: List[str] = []

        for r in raw_records:
            raw_val = r.value
            if raw_val is None or not isinstance(raw_val, (int, float)) or isinstance(raw_val, bool) or not math.isfinite(raw_val) or raw_val < 0:
                excluded_count += 1
                continue
            val = float(raw_val)
            row_sem = getattr(r, "measurement_semantics", None) or SEMANTICS_CPCB_SUBINDEX
            unit = r.unit or ("aqi_subindex" if row_sem == SEMANTICS_CPCB_SUBINDEX else "")
            obs_ts = r.observation_timestamp if r.observation_timestamp.tzinfo else r.observation_timestamp.replace(tzinfo=timezone.utc)
            row_semantics_list.append(row_sem)
            row_units_list.append(unit)
            valid_records.append((obs_ts, r.code, unit, row_sem, val))

        if not valid_records:
            pol_desc = f"'{pollutant}'" if pollutant else "any pollutant"
            station_desc = f" for station '{resolved_station_name}'" if resolved_station_name else " across citywide stations"
            explanation = f"No ground observations found for {pol_desc}{station_desc} between {resolved_start.isoformat()} and {resolved_end.isoformat()}."
            if excluded_count:
                explanation += f" Excluded {excluded_count} negative/non-finite database reading(s)."

            return TimeseriesResponse(
                pollutant=pollutant,
                station_id=resolved_station_int_id,
                station_name=resolved_station_name,
                start_time=resolved_start,
                end_time=resolved_end,
                aggregation=aggregate,
                total_points=0,
                series=[],
                source="CPCB / data.gov.in",
                data_classification="measured_subindex",
                measurement_semantics=SEMANTICS_CPCB_SUBINDEX,
                source_resource_id=CPCB_RESOURCE_ID,
                explanation=explanation
            )

        try:
            resolved_ts_semantics = validate_homogeneous_semantics(row_semantics_list, row_units_list)
        except MixedSemanticsError as exc:
            return TimeseriesResponse(
                pollutant=pollutant,
                station_id=resolved_station_int_id,
                station_name=resolved_station_name,
                start_time=resolved_start,
                end_time=resolved_end,
                aggregation=aggregate,
                total_points=0,
                series=[],
                source="CPCB / data.gov.in",
                data_classification="measured_subindex",
                measurement_semantics="mixed_rejected",
                source_resource_id=CPCB_RESOURCE_ID,
                explanation=f"Refused timeseries aggregation: {exc}",
            )

        # 4. Aggregate data preserving unit and measurement_semantics
        if aggregate.lower() == "raw":
            series_points = [
                TimeseriesDataPoint(
                    timestamp=obs_ts,
                    average_value=round(val, 2),
                    min_value=round(val, 2),
                    max_value=round(val, 2),
                    sample_count=1,
                    pollutant_code=p_code,
                    unit=p_unit,
                    measurement_semantics=p_sem,
                )
                for obs_ts, p_code, p_unit, p_sem, val in valid_records
            ]
        else:
            # Default: hourly bucket aggregation
            buckets = defaultdict(list)
            for obs_dt, p_code, p_unit, p_sem, val in valid_records:
                bucket_dt = obs_dt.replace(minute=0, second=0, microsecond=0)
                buckets[(bucket_dt, p_code, p_unit, p_sem)].append(val)

            series_points = []
            for (bucket_dt, p_code, p_unit, p_sem), vals in sorted(buckets.items(), key=lambda x: x[0][0]):
                series_points.append(
                    TimeseriesDataPoint(
                        timestamp=bucket_dt,
                        average_value=round(sum(vals) / len(vals), 2),
                        min_value=round(min(vals), 2),
                        max_value=round(max(vals), 2),
                        sample_count=len(vals),
                        pollutant_code=p_code,
                        unit=p_unit,
                        measurement_semantics=p_sem,
                    )
                )

        explanation = f"Successfully aggregated {len(valid_records)} observations ({resolved_ts_semantics}) into {len(series_points)} temporal intervals."
        if excluded_count:
            explanation += f" Excluded {excluded_count} negative/non-finite reading(s)."

        data_class = "measured_subindex" if resolved_ts_semantics in SUBINDEX_SEMANTICS else "measured_concentration"
        return TimeseriesResponse(
            pollutant=pollutant,
            station_id=resolved_station_int_id,
            station_name=resolved_station_name,
            start_time=resolved_start,
            end_time=resolved_end,
            aggregation=aggregate,
            total_points=len(series_points),
            series=series_points,
            source="CPCB / data.gov.in",
            data_classification=data_class,
            measurement_semantics=resolved_ts_semantics,
            source_resource_id=CPCB_RESOURCE_ID if resolved_ts_semantics == SEMANTICS_CPCB_SUBINDEX else None,
            explanation=explanation
        )

    except HTTPException:
        raise
    except OperationalError as e:
        logger.error(f"Database operational error in get_station_timeseries: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable."
        )
    except SQLAlchemyError as e:
        logger.error(f"Database query error in get_station_timeseries: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error querying timeseries: {str(e)}"
        )


@router.get("/{station_id}", response_model=StationResponse)
def get_station_by_id(
    station_id: str,
    db: Session = Depends(get_db)
):
    """
    Retrieve single monitoring station by external ID with its latest pollutant observations.
    """
    try:
        station = (
            db.query(MonitoringStation)
            .filter(MonitoringStation.external_id == station_id)
            .first()
        )
        if not station:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Station with ID '{station_id}' not found."
            )

        meas_records = (
            db.query(StationMeasurement, Pollutant.code)
            .join(Pollutant, StationMeasurement.pollutant_id == Pollutant.id)
            .filter(StationMeasurement.station_id == station.id)
            .order_by(StationMeasurement.observation_timestamp.desc())
            .all()
        )

        primary_stations = (
            _get_primary_cpcb_stations(db)
            if getattr(station, "source", None) == "openaq"
            else []
        )

        measurements_by_station, warnings_by_station = _extract_latest_station_pollutants(meas_records)
        return _build_station_response(
            station,
            measurements_by_station.get(station.id, {}),
            warnings_by_station.get(station.id),
            primary_stations=primary_stations,
        )

    except HTTPException:
        raise
    except OperationalError as e:
        logger.error(f"Database operational error in get_station_by_id: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable."
        )
    except SQLAlchemyError as e:
        logger.error(f"Database query error in get_station_by_id: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error querying monitoring station."
        )
