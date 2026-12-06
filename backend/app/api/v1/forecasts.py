import logging
from datetime import datetime
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.open_meteo_service import get_hourly_forecasts, get_or_refresh_weather

logger = logging.getLogger(__name__)

forecasts_router = APIRouter(prefix="/forecasts", tags=["forecasts"])
weather_router = APIRouter(prefix="/weather", tags=["weather"])


class ForecastPointResponse(BaseModel):
    timestamp: datetime
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    no2: Optional[float] = None
    so2: Optional[float] = None
    o3: Optional[float] = None
    co_mgm3: Optional[float] = None
    modelled_aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    dominant_pollutant: Optional[str] = None
    aqi_basis: Optional[str] = None
    aqi_note: Optional[str] = None
    temperature_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    wind_direction_deg: Optional[float] = None
    boundary_layer_height_m: Optional[float] = None


class HourlyForecastResponse(BaseModel):
    source: str
    data_classification: str
    measurement_semantics: str = "modelled_concentration"
    pollutant_units: Dict[str, str] = {}
    aqi_methodology_note: Optional[str] = None
    is_ml_corrected: bool
    ml_note: str
    reference_time: datetime
    latitude: float
    longitude: float
    horizon_hours: int
    total_points: int
    points: List[ForecastPointResponse]
    error: Optional[str] = None


class CurrentWeatherResponse(BaseModel):
    available: bool
    timestamp: Optional[datetime] = None
    ingestion_timestamp: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    temperature_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = None
    surface_pressure_hpa: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    wind_direction_deg: Optional[float] = None
    precipitation_mm: Optional[float] = None
    boundary_layer_height_m: Optional[float] = None
    source: str
    data_classification: str
    measurement_semantics: str = "modelled_meteorology"
    note: Optional[str] = None
    error: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


@forecasts_router.get("/hourly", response_model=HourlyForecastResponse)
async def get_hourly_forecast_endpoint(
    hours: int = Query(72, ge=1, le=120, description="Forecast horizon in hours (24, 48, 72, or up to 120)"),
    pollutant: Optional[str] = Query(None, description="Optional pollutant focus"),
    refresh: bool = Query(False, description="Force fresh Open-Meteo fetch"),
    db: Session = Depends(get_db),
):
    """
    Serve hourly modelled air quality & meteorological forecasts from Open-Meteo (CAMS).
    Explicitly classified as modelled forecasts (not CPCB ground observations).
    """
    try:
        data = await get_hourly_forecasts(db, hours=hours, pollutant=pollutant, force_refresh=refresh)
        return HourlyForecastResponse(**data)
    except Exception as e:
        logger.error(f"Error serving hourly forecasts: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Forecast service error: {str(e)}",
        )


@weather_router.get("/current", response_model=CurrentWeatherResponse)
async def get_current_weather_endpoint(
    refresh: bool = Query(False, description="Force fresh Open-Meteo weather fetch"),
    db: Session = Depends(get_db),
):
    """
    Serve current Bengaluru meteorological observations/analysis from Open-Meteo.
    """
    try:
        data = await get_or_refresh_weather(db, force_refresh=refresh)
        return CurrentWeatherResponse(**data)
    except Exception as e:
        logger.error(f"Error serving current weather: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Weather service error: {str(e)}",
        )
