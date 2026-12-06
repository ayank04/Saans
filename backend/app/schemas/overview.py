from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class OverviewSummaryResponse(BaseModel):
    active_stations_count: int = Field(..., description="Number of currently active monitoring stations")
    reporting_stations_count: int = Field(..., description="Number of stations reporting in the latest observation cycle")
    pm25_average: Optional[float] = Field(None, description="Citywide arithmetic mean PM2.5 CPCB AQI sub-index (0-500 scale)")
    pm10_average: Optional[float] = Field(None, description="Citywide arithmetic mean PM10 CPCB AQI sub-index (0-500 scale)")
    citywide_aqi: Optional[int] = Field(None, description="Overall Indian National Air Quality Index (NAQI)")
    aqi_category: Optional[str] = Field(None, description="NAQI Category: Good, Satisfactory, Moderate, Poor, Very Poor, Severe")
    dominant_pollutant: Optional[str] = Field(None, description="Pollutant driving the maximum sub-index")
    pollutant_averages: Dict[str, float] = Field(default_factory=dict, description="Citywide mean parameter values by pollutant code (CPCB sub-indices on aqi_subindex scale)")
    sub_indices: Dict[str, int] = Field(default_factory=dict, description="Rounded NAQI sub-index per pollutant (0-500 scale)")
    pollutant_units: Dict[str, str] = Field(default_factory=dict, description="Explicit unit per pollutant (e.g. aqi_subindex for CPCB resource 3b01bcb8)")
    measurement_semantics: str = Field("cpcb_subindex", description="Provenance semantics of aggregated measurements (e.g. cpcb_subindex)")
    source_resource_id: Optional[str] = Field("3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69", description="Upstream CPCB data.gov.in resource ID")
    latest_observation_time: Optional[datetime] = Field(None, description="Timestamp when the latest ground observation occurred")
    latest_ingestion_time: Optional[datetime] = Field(None, description="Timestamp when data was persisted to database")
    data_freshness_status: str = Field(..., description="Freshness classification: fresh (0-3h), delayed (>3-24h), stale (>24-72h), outdated (>72h), unavailable")
    observation_age_hours: Optional[float] = Field(None, description="Elapsed hours since latest observation")
    is_stale: bool = Field(..., description="True if data is older than the 3-hour freshness threshold")
    source_provenance: str = Field("CPCB / data.gov.in", description="Originating sensor network provider")
    data_classification: str = Field("measured_subindex", description="Classification of telemetry: measured_subindex vs modelled")
    can_calculate_aqi: bool = Field(..., description="Whether CPCB criteria (>=3 pollutants, including PM2.5 or PM10) were met")
    calculation_notes: Optional[str] = Field(None, description="Methodology, sub-index details or validation notes")
    data_quality_warnings: List[str] = Field(default_factory=list, description="Explicit exclusion reasons, semantic notices, or partial coverage warnings")
    supplementary_openaq_stations_count: int = Field(0, description="Active supplementary OpenAQ physical stations tracked separately from CPCB citywide AQI")

    model_config = ConfigDict(from_attributes=True)
