from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

class TimeseriesDataPoint(BaseModel):
    timestamp: datetime = Field(..., description="Hourly bucket start timestamp (UTC)")
    average_value: float = Field(..., description="Arithmetic mean value for this bucket")
    min_value: Optional[float] = Field(None, description="Minimum observed reading in bucket")
    max_value: Optional[float] = Field(None, description="Maximum observed reading in bucket")
    sample_count: int = Field(..., description="Number of station observations aggregated into this point")
    pollutant_code: str = Field(..., description="Pollutant parameter code (e.g. PM2.5, PM10, NO2)")
    unit: str = Field(..., description="Measurement unit (e.g. aqi_subindex for CPCB resource 3b01bcb8)")
    measurement_semantics: str = Field("cpcb_subindex", description="Explicit measurement semantics tag")

    model_config = ConfigDict(from_attributes=True)

class TimeseriesResponse(BaseModel):
    pollutant: Optional[str] = Field(None, description="Target pollutant code")
    station_id: Optional[int] = Field(None, description="Filtered station ID, or None if citywide")
    station_name: Optional[str] = Field(None, description="Filtered station name, or None if citywide")
    start_time: Optional[datetime] = Field(None, description="Start boundary of queried time window")
    end_time: Optional[datetime] = Field(None, description="End boundary of queried time window")
    aggregation: str = Field("hourly", description="Temporal aggregation method")
    total_points: int = Field(..., description="Number of non-null timeseries points returned")
    series: List[TimeseriesDataPoint] = Field(default_factory=list, description="Ordered chronological timeseries points")
    source: str = Field("CPCB / data.gov.in", description="Source data provider")
    data_classification: str = Field("measured_subindex", description="Pre-computed CPCB AQI sub-indices (0-500 scale)")
    measurement_semantics: str = Field("cpcb_subindex", description="Explicit measurement semantics tag")
    source_resource_id: Optional[str] = Field("3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69", description="Upstream resource provenance")
    explanation: Optional[str] = Field(None, description="Details or explanation when series is empty or filtered")

    model_config = ConfigDict(from_attributes=True)
