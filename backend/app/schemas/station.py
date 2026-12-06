from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class PollutantReading(BaseModel):
    code: str
    value: float
    unit: str
    measurement_semantics: str = "cpcb_subindex"
    source_resource_id: Optional[str] = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
    sensor_id: Optional[str] = None
    provider: Optional[str] = None
    observation_timestamp: datetime
    data_freshness_status: Optional[str] = None
    observation_age_hours: Optional[float] = None
    is_stale: Optional[bool] = None
    unit_warning: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StationResponse(BaseModel):
    id: str
    name: str
    source: str
    provider: Optional[str] = None
    source_location_id: Optional[str] = None
    openaq_station_type: Optional[str] = None  # "reference_mirror" or "community_monitor"
    mirrors_station_id: Optional[str] = None
    station_provenance_note: Optional[str] = None
    measurement_semantics: str = "cpcb_subindex"
    source_resource_id: Optional[str] = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    pollutants: Dict[str, PollutantReading] = {}
    aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    dominant_pollutant: Optional[str] = None
    can_calculate_aqi: bool = False
    aqi_notes: Optional[str] = None
    last_updated: Optional[datetime] = None
    data_freshness_status: str = "unavailable"
    observation_age_hours: Optional[float] = None
    is_stale: bool = True
    data_quality_warnings: List[str] = []
    is_active: bool = True
    is_live: bool = True

    model_config = ConfigDict(from_attributes=True)


class StationListResponse(BaseModel):
    total: int
    stations: List[StationResponse]
    source: str = "cpcb_datagov"
    cpcb_count: int = 0
    openaq_count: int = 0
    openaq_reference_mirror_count: int = 0
    openaq_overlaps_primary_count: int = 0
    openaq_community_count: int = 0
    distinct_physical_stations_count: int = 0
    measurement_semantics: str = "cpcb_subindex"
    source_resource_id: Optional[str] = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
    is_live: bool = True
    latest_ingestion_time: Optional[datetime] = None
    latest_observation_time: Optional[datetime] = None
    data_freshness_status: str = "fresh"  # "fresh", "delayed", "stale", "outdated", "unavailable"
    is_stale: bool = False
