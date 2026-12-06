import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings
from app.ingestion.base import BaseFetcher
from app.ingestion.exceptions import FetchError, IngestionError

logger = logging.getLogger(__name__)

SUPPORTED_OPENAQ_PARAMETERS = {"pm25", "pm10", "no2", "so2", "co", "o3"}


def _parse_utc(ts_str: Optional[str]) -> Optional[datetime]:
    if not ts_str:
        return None
    try:
        dt = datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except ValueError:
        return None


class OpenAQFetcher(BaseFetcher):
    """
    OpenAQ API v3 fetcher for supplementary Bengaluru monitoring stations and latest
    physical sensor measurements.
    """

    def __init__(self, base_url: str = "https://api.openaq.org/v3"):
        self.base_url = base_url.rstrip("/")
        if not settings.OPENAQ_API_KEY:
            raise IngestionError("OPENAQ_API_KEY environment variable is missing.")

    async def fetch_parameters(self, limit: int = 100) -> List[Dict[str, Any]]:
        headers = {"X-API-Key": settings.OPENAQ_API_KEY, "Accept": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(
                    f"{self.base_url}/parameters",
                    params={"limit": limit},
                    headers=headers,
                )
                if res.status_code in (401, 403):
                    raise FetchError(f"OpenAQ Authentication failed: HTTP {res.status_code}")
                if res.status_code == 429:
                    raise FetchError("OpenAQ Rate limit exceeded (HTTP 429)")
                res.raise_for_status()
                return res.json().get("results", [])
        except httpx.HTTPError as e:
            raise FetchError(f"Failed to fetch OpenAQ parameters: {e}")
        except ValueError as e:
            raise FetchError(f"Failed to parse OpenAQ parameters JSON: {e}")

    async def fetch(
        self,
        bbox: Optional[str] = None,
        coordinates: str = "12.9716,77.5946",
        radius: int = 25000,
        limit: int = 100,
        max_locations: Optional[int] = None,
        max_age_days: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        headers = {"X-API-Key": settings.OPENAQ_API_KEY, "Accept": "application/json"}
        resolved_bbox = bbox if bbox is not None else settings.OPENAQ_BENGALURU_BBOX
        resolved_max_locs = max_locations if max_locations is not None else settings.OPENAQ_MAX_LOCATIONS
        resolved_max_age = max_age_days if max_age_days is not None else settings.OPENAQ_LOCATION_MAX_AGE_DAYS

        locations_url = f"{self.base_url}/locations"
        params: Dict[str, Any] = {"limit": limit}
        if resolved_bbox:
            params["bbox"] = resolved_bbox
        else:
            params["coordinates"] = coordinates
            params["radius"] = radius

        raw_data: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                res = await client.get(locations_url, params=params, headers=headers)
                if res.status_code in (401, 403):
                    raise FetchError(f"OpenAQ Authentication failed: HTTP {res.status_code}")
                if res.status_code == 429:
                    raise FetchError("OpenAQ Rate limit exceeded (HTTP 429)")
                res.raise_for_status()

                locations = res.json().get("results", [])
                cutoff: Optional[datetime] = None
                if resolved_max_age and resolved_max_age > 0:
                    cutoff = datetime.now(timezone.utc) - timedelta(days=resolved_max_age)

                fetched_count = 0
                for loc in locations:
                    loc_id = loc.get("id")
                    if not loc_id:
                        continue

                    # Skip retired/unreporting locations before making per-location /latest requests
                    dt_last_raw = (loc.get("datetimeLast") or {}).get("utc")
                    dt_last = _parse_utc(dt_last_raw)
                    if cutoff is not None and (dt_last is None or dt_last < cutoff):
                        continue

                    # Skip locations without any supported pollutant sensors
                    sensors = loc.get("sensors") or []
                    has_supported = any(
                        str((s.get("parameter") or {}).get("name", "")).strip().lower() in SUPPORTED_OPENAQ_PARAMETERS
                        for s in sensors
                    )
                    if sensors and not has_supported:
                        continue

                    if fetched_count >= resolved_max_locs:
                        break

                    latest_url = f"{self.base_url}/locations/{loc_id}/latest"
                    latest_res = await client.get(latest_url, headers=headers)
                    fetched_count += 1
                    if latest_res.status_code == 429:
                        logger.warning("OpenAQ rate limit encountered on /latest; stopping extra location calls safely.")
                        break
                    if latest_res.status_code == 200:
                        measurements = latest_res.json().get("results", [])
                        raw_data.append(
                            {
                                "location": loc,
                                "measurements": measurements,
                            }
                        )

                return raw_data
        except httpx.HTTPError as e:
            raise FetchError(f"Failed to fetch OpenAQ data: {e}")
        except ValueError as e:
            raise FetchError(f"Failed to parse OpenAQ JSON: {e}")
