import logging
import math
from collections import Counter
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta
from app.ingestion.base import BaseNormalizer

logger = logging.getLogger(__name__)

# CPCB / data.gov.in publishes timestamps in Indian Standard Time (UTC+05:30)
IST = timezone(timedelta(hours=5, minutes=30))

# CPCB / data.gov.in resource 3b01bcb8 publishes pre-computed 0-500 pollutant AQI sub-indices (dimensionless)
CPCB_RESOURCE_ID = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"

# Sanity ceiling above CPCB 0-500 sub-index scale to reject corrupted spikes while flagging 501-1000 in engine
SUBINDEX_SANITY_CEILING = 1000.0
PHYSICAL_SANITY_CEILINGS = {
    "PM2.5": SUBINDEX_SANITY_CEILING,
    "PM10": SUBINDEX_SANITY_CEILING,
    "NO2": SUBINDEX_SANITY_CEILING,
    "SO2": SUBINDEX_SANITY_CEILING,
    "CO": SUBINDEX_SANITY_CEILING,
    "O3": SUBINDEX_SANITY_CEILING,
    "NH3": SUBINDEX_SANITY_CEILING,
}


class CPCBDataGovNormalizer(BaseNormalizer):
    def normalize(self, raw_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        measurements: List[Dict[str, Any]] = []
        stations: Dict[str, Dict[str, Any]] = {}
        excluded: List[Dict[str, Any]] = []
        exclusion_counts: Counter = Counter()

        pollutant_map = {
            "pm2.5": "PM2.5",
            "pm10": "PM10",
            "no2": "NO2",
            "so2": "SO2",
            "co": "CO",
            "ozone": "O3",
            "o3": "O3",
            "nh3": "NH3",
        }

        def _record_exclusion(reason: str, record: Dict[str, Any], detail: str = "") -> None:
            exclusion_counts[reason] += 1
            excluded.append(
                {
                    "reason": reason,
                    "station": record.get("station"),
                    "pollutant_id": record.get("pollutant_id"),
                    "raw_value": record.get("avg_value") if record.get("avg_value") is not None else record.get("pollutant_avg"),
                    "last_update": record.get("last_update"),
                    "detail": detail,
                }
            )

        for record in raw_data:
            station_name = record.get("station")
            if not station_name:
                _record_exclusion("missing_station_name", record, "Record omitted station name.")
                continue

            last_update_str = record.get("last_update")
            obs_time: Optional[datetime] = None
            if last_update_str:
                raw_ts = str(last_update_str).strip()
                for fmt in ("%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
                    try:
                        # Parse naive datetime and assign IST timezone, then convert to UTC
                        dt_naive = datetime.strptime(raw_ts, fmt)
                        obs_time = dt_naive.replace(tzinfo=IST).astimezone(timezone.utc)
                        break
                    except ValueError:
                        continue
                else:
                    try:
                        dt = datetime.fromisoformat(raw_ts)
                        if dt.tzinfo is None:
                            obs_time = dt.replace(tzinfo=IST).astimezone(timezone.utc)
                        else:
                            obs_time = dt.astimezone(timezone.utc)
                    except ValueError:
                        obs_time = None

            if obs_time is None:
                _record_exclusion(
                    "missing_or_invalid_timestamp",
                    record,
                    f"Unparseable or missing last_update '{last_update_str}'; refused to substitute wall-clock time.",
                )
                continue

            lat_raw = record.get("latitude")
            lon_raw = record.get("longitude")
            try:
                lat = float(lat_raw) if lat_raw not in (None, "") else None
                lon = float(lon_raw) if lon_raw not in (None, "") else None
                if lat is not None and (not math.isfinite(lat) or not (-90.0 <= lat <= 90.0)):
                    lat = None
                if lon is not None and (not math.isfinite(lon) or not (-180.0 <= lon <= 180.0)):
                    lon = None
            except (TypeError, ValueError):
                lat = None
                lon = None

            stations[station_name] = {
                "name": station_name,
                "external_id": station_name,
                "source": "cpcb_datagov",
                "latitude": lat,
                "longitude": lon,
            }

            pollutant_id = str(record.get("pollutant_id", "")).strip().lower()
            if pollutant_id not in pollutant_map:
                _record_exclusion(
                    "unknown_pollutant",
                    record,
                    f"Unsupported pollutant_id '{record.get('pollutant_id')}'.",
                )
                continue

            canonical_code = pollutant_map[pollutant_id]
            raw_val = record.get("avg_value") if record.get("avg_value") is not None else record.get("pollutant_avg")
            if raw_val is None or raw_val == "" or str(raw_val).strip().upper() == "NA":
                _record_exclusion("missing_or_na_value", record, "Upstream reported NA/blank value.")
                continue

            try:
                val = float(raw_val)
            except (TypeError, ValueError):
                _record_exclusion("unparseable_value", record, f"Non-numeric value '{raw_val}'.")
                continue

            if not math.isfinite(val):
                _record_exclusion("non_finite_value", record, f"Non-finite value '{raw_val}'.")
                continue

            if val < 0:
                _record_exclusion("negative_value", record, f"Negative reading {val} rejected.")
                continue

            ceiling = PHYSICAL_SANITY_CEILINGS.get(canonical_code)
            if ceiling is not None and val > ceiling:
                _record_exclusion(
                    "outlier_above_physical_ceiling",
                    record,
                    f"Reading {val} exceeds sanity ceiling ({ceiling}) for {canonical_code}.",
                )
                continue

            # Resource 3b01bcb8 emits dimensionless 0-500 integer CPCB AQI sub-indices without pollutant_unit.
            # Never infer ug/m3 or mg/m3 for these records.
            raw_unit = str(record.get("pollutant_unit") or "").strip().lower()
            if raw_unit in {"aqi_subindex", "subindex", "sub-index", ""}:
                unit = "aqi_subindex"
                measurement_semantics = "cpcb_subindex"
            else:
                # Preserve explicit non-empty upstream concentration units only if ever introduced
                unit = str(record.get("pollutant_unit")).strip()
                measurement_semantics = "cpcb_concentration"

            measurements.append(
                {
                    "station_external_id": station_name,
                    "pollutant_code": canonical_code,
                    "value": val,
                    "unit": unit,
                    "measurement_semantics": measurement_semantics,
                    "source_resource_id": CPCB_RESOURCE_ID,
                    "observation_timestamp": obs_time,
                    "source": "cpcb_datagov",
                }
            )

        data_quality_warnings: List[str] = [
            f"Excluded {cnt} record(s) due to {reason}"
            for reason, cnt in sorted(exclusion_counts.items())
        ]
        if data_quality_warnings:
            logger.warning("CPCB normalization exclusions: %s", "; ".join(data_quality_warnings))

        return {
            "monitoring_stations": list(stations.values()),
            "station_measurements": measurements,
            "excluded_records": excluded,
            "data_quality_warnings": data_quality_warnings,
        }
