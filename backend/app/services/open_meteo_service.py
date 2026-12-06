"""
Open-Meteo Air Quality & Weather Service.

Fetches, persists, and serves modelled air quality forecasts (CAMS/ECMWF via Open-Meteo)
and meteorological data (Open-Meteo Weather) strictly isolated from CPCB ground-station
measurements.
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
import httpx
from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.schema import CAMSForecastData, Pollutant, WeatherObservation
from app.services.aqi_engine import (
    SEMANTICS_MODELLED_CONCENTRATION,
    calculate_aqi_from_concentrations,
)

MODELLED_METEOROLOGY_SEMANTICS = "modelled_meteorology"

logger = logging.getLogger(__name__)

BENGALURU_LAT = 12.9716
BENGALURU_LON = 77.5946
OPEN_METEO_AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
OPEN_METEO_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

AQ_POLLUTANT_MAP = {
    "pm2_5": ("PM2.5", "μg/m³"),
    "pm10": ("PM10", "μg/m³"),
    "nitrogen_dioxide": ("NO2", "μg/m³"),
    "sulphur_dioxide": ("SO2", "μg/m³"),
    "ozone": ("O3", "μg/m³"),
    "carbon_monoxide": ("CO", "μg/m³"),
}


def _parse_utc_iso(ts_str: str) -> datetime:
    dt = datetime.fromisoformat(ts_str)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def fetch_live_weather_payload(
    lat: float = BENGALURU_LAT, lon: float = BENGALURU_LON
) -> Dict[str, Any]:
    """Fetch current meteorological conditions + hourly boundary layer height from Open-Meteo."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m,precipitation",
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,boundary_layer_height",
        "forecast_days": 5,
        "timezone": "UTC",
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(OPEN_METEO_WEATHER_URL, params=params)
        resp.raise_for_status()
        return resp.json()


async def fetch_live_air_quality_payload(
    lat: float = BENGALURU_LAT, lon: float = BENGALURU_LON
) -> Dict[str, Any]:
    """
    Fetch trailing 24h + 5-day (120h) hourly modelled air quality forecast from Open-Meteo (CAMS).
    Including past_days=1 supplies genuine trailing 24h/8h windows required by CPCB NAQI.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "pm10,pm2_5,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide",
        "past_days": 1,
        "forecast_days": 5,
        "timezone": "UTC",
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(OPEN_METEO_AQ_URL, params=params)
        resp.raise_for_status()
        return resp.json()


def _extract_current_blh(weather_payload: Dict[str, Any], target_time: datetime) -> Optional[float]:
    hourly = weather_payload.get("hourly", {})
    times = hourly.get("time", [])
    blh_vals = hourly.get("boundary_layer_height", [])
    if not times or not blh_vals:
        return None
    target_hour_str = target_time.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    for idx, t in enumerate(times):
        if t.startswith(target_hour_str) and idx < len(blh_vals):
            return blh_vals[idx]
    return blh_vals[0] if blh_vals else None


async def get_or_refresh_weather(
    db: Session, force_refresh: bool = False
) -> Dict[str, Any]:
    """
    Return current meteorological conditions from Open-Meteo, persisting new snapshots
    into weather_observations when stale (>30 mins) or absent.
    """
    now = datetime.now(timezone.utc)
    latest_obs: Optional[WeatherObservation] = (
        db.query(WeatherObservation)
        .filter(WeatherObservation.source == "open_meteo")
        .order_by(WeatherObservation.timestamp.desc())
        .first()
    )

    should_fetch = force_refresh or latest_obs is None
    if latest_obs is not None:
        obs_ts = latest_obs.timestamp
        if obs_ts.tzinfo is None:
            obs_ts = obs_ts.replace(tzinfo=timezone.utc)
        if (now - obs_ts).total_seconds() > 1800:
            should_fetch = True

    blh_m: Optional[float] = None
    live_fetch_error: Optional[str] = None

    if should_fetch:
        try:
            payload = await fetch_live_weather_payload()
            current = payload.get("current", {})
            obs_ts_str = current.get("time")
            obs_ts = _parse_utc_iso(obs_ts_str) if obs_ts_str else now
            actual_lat = payload.get("latitude", BENGALURU_LAT)
            actual_lon = payload.get("longitude", BENGALURU_LON)
            loc_wkt = f"POINT({actual_lon} {actual_lat})"

            blh_m = _extract_current_blh(payload, obs_ts)

            # Persist only if timestamp is newer than latest stored timestamp
            existing_same_ts = (
                db.query(WeatherObservation)
                .filter(
                    WeatherObservation.source == "open_meteo",
                    WeatherObservation.timestamp == obs_ts,
                )
                .first()
            )
            if existing_same_ts is None:
                record = WeatherObservation(
                    timestamp=obs_ts,
                    location=WKTElement(loc_wkt, srid=4326),
                    temperature=current.get("temperature_2m"),
                    humidity=current.get("relative_humidity_2m"),
                    pressure=current.get("surface_pressure"),
                    wind_speed=current.get("wind_speed_10m"),
                    wind_direction=current.get("wind_direction_10m"),
                    precipitation=current.get("precipitation", 0.0),
                    source="open_meteo",
                    measurement_semantics=MODELLED_METEOROLOGY_SEMANTICS,
                    ingestion_timestamp=now,
                )
                db.add(record)
                db.commit()
                db.refresh(record)
                latest_obs = record
            else:
                latest_obs = existing_same_ts
        except Exception as e:
            logger.warning(f"Open-Meteo weather refresh failed: {e}")
            live_fetch_error = str(e)
            db.rollback()
    else:
        # Attempt quick fetch just for boundary layer height if not stored in schema
        try:
            payload = await fetch_live_weather_payload()
            blh_m = _extract_current_blh(payload, now)
        except Exception:
            blh_m = None

    if latest_obs is None:
        return {
            "available": False,
            "source": "Open-Meteo Weather API",
            "data_classification": "modelled",
            "measurement_semantics": MODELLED_METEOROLOGY_SEMANTICS,
            "error": live_fetch_error or "No weather observations available.",
        }

    obs_ts = latest_obs.timestamp
    if obs_ts.tzinfo is None:
        obs_ts = obs_ts.replace(tzinfo=timezone.utc)

    return {
        "available": True,
        "timestamp": obs_ts,
        "ingestion_timestamp": latest_obs.ingestion_timestamp,
        "latitude": BENGALURU_LAT,
        "longitude": BENGALURU_LON,
        "temperature_c": latest_obs.temperature,
        "relative_humidity_pct": latest_obs.humidity,
        "surface_pressure_hpa": latest_obs.pressure,
        "wind_speed_kmh": latest_obs.wind_speed,
        "wind_direction_deg": latest_obs.wind_direction,
        "precipitation_mm": latest_obs.precipitation,
        "boundary_layer_height_m": blh_m,
        "source": "Open-Meteo Weather API",
        "data_classification": "modelled",
        "measurement_semantics": MODELLED_METEOROLOGY_SEMANTICS,
        "note": live_fetch_error,
    }


def _persist_cams_forecasts(
    db: Session, aq_payload: Dict[str, Any], reference_time: datetime
) -> int:
    """Persist Open-Meteo/CAMS forecast records into cams_forecast_data."""
    hourly = aq_payload.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return 0

    lat = aq_payload.get("latitude", BENGALURU_LAT)
    lon = aq_payload.get("longitude", BENGALURU_LON)
    loc_wkt = f"POINT({lon} {lat})"

    pollutants = {p.code: p.id for p in db.execute(select(Pollutant)).scalars().all()}
    rows_to_insert: List[Dict[str, Any]] = []

    for i, t_str in enumerate(times):
        try:
            valid_time = _parse_utc_iso(t_str)
        except ValueError:
            continue

        for om_key, (pol_code, unit) in AQ_POLLUTANT_MAP.items():
            if pol_code not in pollutants:
                continue
            series = hourly.get(om_key)
            if not series or i >= len(series) or series[i] is None:
                continue

            rows_to_insert.append(
                {
                    "reference_time": reference_time,
                    "valid_time": valid_time,
                    "location": WKTElement(loc_wkt, srid=4326),
                    "pollutant_id": pollutants[pol_code],
                    "value": float(series[i]),
                    "unit": unit,
                    "source": "Open-Meteo/CAMS",
                    "measurement_semantics": SEMANTICS_MODELLED_CONCENTRATION,
                }
            )

    if not rows_to_insert:
        return 0

    stmt = (
        insert(CAMSForecastData)
        .values(rows_to_insert)
        .on_conflict_do_nothing(
            index_elements=["reference_time", "valid_time", "location", "pollutant_id"]
        )
    )
    res = db.execute(stmt)
    db.commit()
    return int(res.rowcount or 0)


def _build_forecast_points_from_timeline(
    timeline: Dict[datetime, Dict[str, Any]],
    current_hour: datetime,
    end_cutoff: datetime,
) -> List[Dict[str, Any]]:
    """
    Build hourly forecast points from physical Open-Meteo/CAMS concentrations.
    Computes CPCB NAQI strictly from genuine trailing 24h (>=16h) / 8h (>=6h)
    rolling windows; sets modelled_aqi=None if rolling history is incomplete.
    """
    sorted_times = sorted(timeline.keys())
    points: List[Dict[str, Any]] = []

    for vt in sorted_times:
        if vt < current_hour or vt >= end_cutoff:
            continue

        cur = timeline[vt]
        w_start_24h = vt - timedelta(hours=23)
        w_start_8h = vt - timedelta(hours=7)

        rolling_means: Dict[str, float] = {}
        rolling_counts: Dict[str, int] = {}

        for pol_key, api_code, window_start in [
            ("pm25", "PM2.5", w_start_24h),
            ("pm10", "PM10", w_start_24h),
            ("no2", "NO2", w_start_24h),
            ("so2", "SO2", w_start_24h),
            ("o3", "O3", w_start_8h),
            ("co_mgm3", "CO", w_start_8h),
        ]:
            vals = [
                float(timeline[t][pol_key])
                for t in sorted_times
                if window_start <= t <= vt and timeline[t].get(pol_key) is not None
            ]
            if vals:
                rolling_means[api_code] = sum(vals) / len(vals)
                rolling_counts[api_code] = len(vals)

        modelled_aqi, aqi_cat, dom_pol, _, aqi_notes = calculate_aqi_from_concentrations(
            rolling_means,
            averaging_hours=rolling_counts,
            enforce_averaging_windows=True,
            source_semantics=SEMANTICS_MODELLED_CONCENTRATION,
        )

        pm25_val = round(float(cur["pm25"]), 2) if cur.get("pm25") is not None else None
        pm10_val = round(float(cur["pm10"]), 2) if cur.get("pm10") is not None else None
        no2_val = round(float(cur["no2"]), 2) if cur.get("no2") is not None else None
        so2_val = round(float(cur["so2"]), 2) if cur.get("so2") is not None else None
        o3_val = round(float(cur["o3"]), 2) if cur.get("o3") is not None else None
        co_val = round(float(cur["co_mgm3"]), 3) if cur.get("co_mgm3") is not None else None

        # Skip trailing horizon hours where CAMS has not published any pollutant data
        if (
            pm25_val is None
            and pm10_val is None
            and no2_val is None
            and so2_val is None
            and o3_val is None
            and co_val is None
            and modelled_aqi is None
        ):
            continue

        w_ctx = cur.get("weather") or {}
        points.append(
            {
                "timestamp": vt,
                "pm25": pm25_val,
                "pm10": pm10_val,
                "no2": no2_val,
                "so2": so2_val,
                "o3": o3_val,
                "co_mgm3": co_val,
                "modelled_aqi": modelled_aqi,
                "aqi_category": aqi_cat,
                "dominant_pollutant": dom_pol,
                "aqi_basis": (
                    "rolling_cpcb_window"
                    if modelled_aqi is not None
                    else "insufficient_rolling_window"
                ),
                "aqi_note": aqi_notes,
                "temperature_c": w_ctx.get("temperature_c"),
                "relative_humidity_pct": w_ctx.get("relative_humidity_pct"),
                "wind_speed_kmh": w_ctx.get("wind_speed_kmh"),
                "wind_direction_deg": w_ctx.get("wind_direction_deg"),
                "boundary_layer_height_m": w_ctx.get("boundary_layer_height_m"),
            }
        )

    return points


async def get_hourly_forecasts(
    db: Session,
    hours: int = 72,
    pollutant: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Fetch and serve hourly Open-Meteo Air Quality & Weather forecasts (up to 120h).
    Persists CAMS air quality series to cams_forecast_data while returning complete
    hourly modelled concentrations and CPCB-window rolling AQI when valid history exists.
    """
    now = datetime.now(timezone.utc)
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    ref_hour = current_hour

    aq_payload: Optional[Dict[str, Any]] = None
    weather_payload: Optional[Dict[str, Any]] = None
    live_error: Optional[str] = None

    try:
        aq_payload = await fetch_live_air_quality_payload()
        weather_payload = await fetch_live_weather_payload()
    except Exception as e:
        logger.warning(f"Live Open-Meteo forecast fetch failed: {e}")
        live_error = str(e)

    # Persist into cams_forecast_data if we don't already have this hour's reference_time
    if aq_payload:
        try:
            existing_ref = db.query(func.max(CAMSForecastData.reference_time)).scalar()
            if existing_ref and existing_ref.tzinfo is None:
                existing_ref = existing_ref.replace(tzinfo=timezone.utc)
            if force_refresh or existing_ref is None or (now - existing_ref).total_seconds() > 3600:
                _persist_cams_forecasts(db, aq_payload, ref_hour)
        except Exception as e:
            logger.warning(f"Failed to persist CAMS forecasts: {e}")
            db.rollback()

    end_cutoff = current_hour + timedelta(hours=hours)
    timeline: Dict[datetime, Dict[str, Any]] = {}

    if aq_payload and "hourly" in aq_payload:
        aq_h = aq_payload["hourly"]
        aq_times = aq_h.get("time", [])

        w_lookup: Dict[str, Dict[str, Any]] = {}
        if weather_payload and "hourly" in weather_payload:
            wh = weather_payload["hourly"]
            w_times = wh.get("time", [])
            for idx, wt in enumerate(w_times):
                key = wt[:16]
                w_lookup[key] = {
                    "temperature_c": wh.get("temperature_2m", [None])[idx] if idx < len(wh.get("temperature_2m", [])) else None,
                    "relative_humidity_pct": wh.get("relative_humidity_2m", [None])[idx] if idx < len(wh.get("relative_humidity_2m", [])) else None,
                    "wind_speed_kmh": wh.get("wind_speed_10m", [None])[idx] if idx < len(wh.get("wind_speed_10m", [])) else None,
                    "wind_direction_deg": wh.get("wind_direction_10m", [None])[idx] if idx < len(wh.get("wind_direction_10m", [])) else None,
                    "boundary_layer_height_m": wh.get("boundary_layer_height", [None])[idx] if idx < len(wh.get("boundary_layer_height", [])) else None,
                }

        lookback_start = current_hour - timedelta(hours=24)
        for i, t_str in enumerate(aq_times):
            try:
                vt = _parse_utc_iso(t_str)
            except ValueError:
                continue
            if vt < lookback_start or vt >= end_cutoff:
                continue

            pm25 = aq_h.get("pm2_5", [None])[i] if i < len(aq_h.get("pm2_5", [])) else None
            pm10 = aq_h.get("pm10", [None])[i] if i < len(aq_h.get("pm10", [])) else None
            no2 = aq_h.get("nitrogen_dioxide", [None])[i] if i < len(aq_h.get("nitrogen_dioxide", [])) else None
            so2 = aq_h.get("sulphur_dioxide", [None])[i] if i < len(aq_h.get("sulphur_dioxide", [])) else None
            o3 = aq_h.get("ozone", [None])[i] if i < len(aq_h.get("ozone", [])) else None
            co_ugm3 = aq_h.get("carbon_monoxide", [None])[i] if i < len(aq_h.get("carbon_monoxide", [])) else None

            timeline[vt] = {
                "pm25": pm25,
                "pm10": pm10,
                "no2": no2,
                "so2": so2,
                "o3": o3,
                "co_mgm3": (float(co_ugm3) / 1000.0) if co_ugm3 is not None else None,
                "weather": w_lookup.get(t_str[:16], {}),
            }
        points = _build_forecast_points_from_timeline(timeline, current_hour, end_cutoff)
    else:
        # Fallback to latest stored cams_forecast_data in database (including up to 24h prior lookback)
        latest_ref = db.query(func.max(CAMSForecastData.reference_time)).scalar()
        if latest_ref is not None:
            lookback_start = current_hour - timedelta(hours=24)
            rows = (
                db.query(CAMSForecastData, Pollutant.code)
                .join(Pollutant, CAMSForecastData.pollutant_id == Pollutant.id)
                .filter(CAMSForecastData.reference_time == latest_ref)
                .filter(CAMSForecastData.valid_time >= lookback_start)
                .filter(CAMSForecastData.valid_time < end_cutoff)
                .order_by(CAMSForecastData.valid_time.asc())
                .all()
            )
            grouped: Dict[datetime, Dict[str, float]] = {}
            for row, code in rows:
                vt = row.valid_time if row.valid_time.tzinfo else row.valid_time.replace(tzinfo=timezone.utc)
                grouped.setdefault(vt, {})[code] = float(row.value)

            for vt, vals in grouped.items():
                timeline[vt] = {
                    "pm25": vals.get("PM2.5"),
                    "pm10": vals.get("PM10"),
                    "no2": vals.get("NO2"),
                    "so2": vals.get("SO2"),
                    "o3": vals.get("O3"),
                    "co_mgm3": (vals["CO"] / 1000.0) if "CO" in vals else None,
                    "weather": {},
                }
            ref_hour = latest_ref if latest_ref.tzinfo else latest_ref.replace(tzinfo=timezone.utc)
            points = _build_forecast_points_from_timeline(timeline, current_hour, end_cutoff)
        else:
            points = []

    return {
        "source": "Open-Meteo Air Quality & Weather (CAMS Regional Model)",
        "data_classification": "modelled",
        "measurement_semantics": SEMANTICS_MODELLED_CONCENTRATION,
        "pollutant_units": {
            "PM2.5": "μg/m³",
            "PM10": "μg/m³",
            "NO2": "μg/m³",
            "SO2": "μg/m³",
            "O3": "μg/m³",
            "CO": "mg/m³",
        },
        "aqi_methodology_note": (
            "Modelled NAQI is calculated strictly from physical CAMS concentrations using CPCB rolling "
            "24h (>=16/24h for PM2.5, PM10, NO2, SO2) and 8h (>=6/8h for CO, O3) averages. "
            "Hours without complete trailing windows report physical concentrations only with modelled_aqi=null."
        ),
        "is_ml_corrected": False,
        "ml_note": "Raw NWP/CAMS modelled forecast. Local XGBoost bias correction is not yet trained or active.",
        "reference_time": ref_hour,
        "latitude": BENGALURU_LAT,
        "longitude": BENGALURU_LON,
        "horizon_hours": hours,
        "total_points": len(points),
        "points": points,
        "error": live_error if not points else None,
    }
