import logging
import math
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from app.ingestion.base import BaseNormalizer

logger = logging.getLogger(__name__)

OPENAQ_SEMANTICS = "openaq_concentration"
CO_PPB_MIN_PLAUSIBLE_AMBIENT = 20.0


def evaluate_openaq_unit_warning(
    pollutant_code: str,
    value: float,
    unit: Optional[str],
    sensor_id: Optional[str] = None,
    param_id: Optional[Any] = None,
) -> Optional[str]:
    """
    Detect questionable upstream OpenAQ units without silently converting values.
    Specifically flags ambient CO reported below 20 ppb (characteristic of mg/m3 or ppm
    values tagged upstream under OpenAQ parameter id=102 'co ppb').
    """
    unit_norm = (unit or "").strip().lower()
    if not unit_norm or unit_norm in ("unknown", "n/a", "na", "null", "none", "-"):
        sensor_ctx = f" (sensor #{sensor_id})" if sensor_id else ""
        return f"Missing or unknown unit metadata on OpenAQ {pollutant_code} reading{sensor_ctx}; numeric value hidden from normal summaries until verified."

    if pollutant_code.upper() == "CO" and unit_norm == "ppb" and 0.0 <= value < CO_PPB_MIN_PLAUSIBLE_AMBIENT:
        pid_ctx = f", parameter id={param_id}" if param_id is not None else ""
        sid_ctx = f"sensor #{sensor_id}" if sensor_id else "CO sensor"
        return (
            f"Unusually low CO reading ({value} ppb on {sid_ctx}{pid_ctx}; < {CO_PPB_MIN_PLAUSIBLE_AMBIENT:g} ppb): "
            "possible upstream OpenAQ mg/m³ or ppm unit mislabeling. Value preserved verbatim without conversion."
        )
    return None


def _parse_utc_timestamp(ts_str: Optional[str]) -> Optional[datetime]:
    if not ts_str:
        return None
    try:
        dt = datetime.fromisoformat(str(ts_str).strip().replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except ValueError:
        return None


class OpenAQNormalizer(BaseNormalizer):
    """
    Normalize OpenAQ API v3 location + sensor latest measurements into SAANS
    station and measurement records while strictly preserving original physical units,
    values, sensor/location provenance, and measurement semantics.
    """

    POLLUTANT_MAP = {
        "pm25": "PM2.5",
        "pm10": "PM10",
        "no2": "NO2",
        "so2": "SO2",
        "co": "CO",
        "o3": "O3",
    }

    def normalize(self, raw_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        stations: List[Dict[str, Any]] = []
        measurements: List[Dict[str, Any]] = []
        excluded: List[Dict[str, Any]] = []
        exclusion_counts: Counter = Counter()

        for payload in raw_data:
            loc = payload.get("location", {})
            meas_list = payload.get("measurements", [])

            raw_loc_id = loc.get("id")
            if raw_loc_id is None:
                exclusion_counts["missing_location_id"] += 1
                continue

            loc_id = str(raw_loc_id)
            external_id = f"openaq_{loc_id}"
            name = str(loc.get("name") or f"OpenAQ_{loc_id}").strip()
            coords = loc.get("coordinates") or {}
            provider = str((loc.get("provider") or {}).get("name") or "OpenAQ").strip()

            lat = coords.get("latitude")
            lon = coords.get("longitude")
            try:
                lat_f = float(lat) if lat is not None else None
                lon_f = float(lon) if lon is not None else None
                if lat_f is not None and (not math.isfinite(lat_f) or not (-90.0 <= lat_f <= 90.0)):
                    lat_f = None
                if lon_f is not None and (not math.isfinite(lon_f) or not (-180.0 <= lon_f <= 180.0)):
                    lon_f = None
            except (TypeError, ValueError):
                lat_f, lon_f = None, None

            # Map sensor IDs -> parameter metadata (OpenAQ v3 /latest returns sensorsId cleanly)
            sensor_lookup: Dict[Any, Dict[str, Any]] = {}
            for s in loc.get("sensors") or []:
                sid = s.get("id")
                if sid is not None:
                    sensor_lookup[sid] = s

            stations.append(
                {
                    "name": name,
                    "external_id": external_id,
                    "source": "openaq",
                    "provider": provider,
                    "source_location_id": loc_id,
                    "latitude": lat_f,
                    "longitude": lon_f,
                }
            )

            # Deduplicate multiple sensors per pollutant at a single location (keep newest sensor reading)
            latest_per_pollutant: Dict[str, Tuple[datetime, Dict[str, Any]]] = {}

            for m in meas_list:
                sensor_id = m.get("sensorsId") or m.get("sensorId")
                sensor_meta = sensor_lookup.get(sensor_id, {})

                param_name = (
                    (m.get("parameter") or {}).get("name")
                    or (sensor_meta.get("parameter") or {}).get("name")
                    or ""
                ).strip().lower()

                if param_name not in self.POLLUTANT_MAP:
                    exclusion_counts["unsupported_parameter"] += 1
                    continue

                canonical_code = self.POLLUTANT_MAP[param_name]
                raw_val = m.get("value")
                if (
                    raw_val is None
                    or isinstance(raw_val, bool)
                    or not isinstance(raw_val, (int, float))
                    or not math.isfinite(raw_val)
                ):
                    exclusion_counts["non_finite_or_null_value"] += 1
                    excluded.append({"location": name, "parameter": canonical_code, "reason": "non_finite_or_null_value"})
                    continue

                val = float(raw_val)
                if val < 0:
                    exclusion_counts["negative_value"] += 1
                    excluded.append({"location": name, "parameter": canonical_code, "reason": "negative_value"})
                    continue

                dt_str = (
                    (m.get("datetime") or {}).get("utc")
                    or (m.get("period") or {}).get("datetimeTo")
                )
                obs_time = _parse_utc_timestamp(dt_str)
                if obs_time is None:
                    exclusion_counts["missing_or_invalid_timestamp"] += 1
                    excluded.append({"location": name, "parameter": canonical_code, "reason": "missing_or_invalid_timestamp"})
                    continue

                raw_unit = (
                    m.get("unit")
                    or (m.get("parameter") or {}).get("units")
                    or (sensor_meta.get("parameter") or {}).get("units")
                )
                unit = str(raw_unit).strip() if raw_unit else "unknown"
                if unit == "unknown":
                    exclusion_counts["missing_unit_metadata"] += 1

                param_id = (
                    (m.get("parameter") or {}).get("id")
                    or (sensor_meta.get("parameter") or {}).get("id")
                )
                sensor_id_str = str(sensor_id) if sensor_id is not None else None
                unit_warn = evaluate_openaq_unit_warning(
                    canonical_code,
                    val,
                    None if unit == "unknown" else unit,
                    sensor_id=sensor_id_str,
                    param_id=param_id,
                )
                if unit_warn:
                    exclusion_counts["questionable_unit_flagged"] += 1
                    logger.warning(f"{name}: {unit_warn}")

                resource_id = (
                    f"openaq:v3:loc:{loc_id}:sensor:{sensor_id_str}"
                    if sensor_id_str
                    else f"openaq:v3:loc:{loc_id}"
                )

                candidate = {
                    "station_external_id": external_id,
                    "pollutant_code": canonical_code,
                    "value": val,
                    "unit": unit,
                    "measurement_semantics": OPENAQ_SEMANTICS,
                    "source_resource_id": resource_id,
                    "source_location_id": loc_id,
                    "source_sensor_id": sensor_id_str,
                    "source_provider": provider,
                    "observation_timestamp": obs_time,
                    "source": "openaq",
                }

                prev = latest_per_pollutant.get(canonical_code)
                if prev is None or obs_time > prev[0]:
                    latest_per_pollutant[canonical_code] = (obs_time, candidate)

            loc_last_dt = _parse_utc_timestamp((loc.get("datetimeLast") or {}).get("utc"))
            owner_name = str((loc.get("owner") or {}).get("name") or "").strip()
            if owner_name and "indoor" in owner_name.lower():
                exclusion_counts["indoor_owner_flagged"] += 1
                logger.info(
                    f"OpenAQ location {loc_id} ({name}) owner metadata indicates indoor placement ('{owner_name}')."
                )

            if latest_per_pollutant:
                freshest_target_ts = max(ts for ts, _ in latest_per_pollutant.values())
                for rec_ts, rec in latest_per_pollutant.values():
                    if loc_last_dt and (loc_last_dt - rec_ts).total_seconds() > 86400:
                        exclusion_counts["location_vs_sensor_freshness_lag"] += 1
                    elif (freshest_target_ts - rec_ts).total_seconds() > 86400:
                        exclusion_counts["inter_sensor_freshness_lag"] += 1
                    measurements.append(rec)

        warnings = [f"OpenAQ excluded {cnt} record(s) due to {reason}" for reason, cnt in sorted(exclusion_counts.items())]
        return {
            "monitoring_stations": stations,
            "station_measurements": measurements,
            "excluded_records": excluded,
            "data_quality_warnings": warnings,
        }
