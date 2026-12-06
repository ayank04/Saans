import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db

client = TestClient(app)


def test_get_current_weather_endpoint():
    mock_db = MagicMock()
    sample_weather = {
        "available": True,
        "timestamp": datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc),
        "ingestion_timestamp": datetime(2026, 12, 1, 17, 5, tzinfo=timezone.utc),
        "latitude": 12.9716,
        "longitude": 77.5946,
        "temperature_c": 21.4,
        "relative_humidity_pct": 68.0,
        "surface_pressure_hpa": 918.5,
        "wind_speed_kmh": 8.4,
        "wind_direction_deg": 75.0,
        "precipitation_mm": 0.0,
        "boundary_layer_height_m": 420.0,
        "source": "Open-Meteo Weather API",
        "data_classification": "modelled",
        "note": None,
    }

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.forecasts.get_or_refresh_weather", AsyncMock(return_value=sample_weather)):
            resp = client.get("/api/v1/weather/current")
            assert resp.status_code == 200
            data = resp.json()
            assert data["available"] is True
            assert data["data_classification"] == "modelled"
            assert data["temperature_c"] == 21.4
            assert data["boundary_layer_height_m"] == 420.0
    finally:
        app.dependency_overrides.clear()


def test_get_hourly_forecasts_endpoint():
    mock_db = MagicMock()
    sample_forecast = {
        "source": "Open-Meteo Air Quality & Weather (CAMS Regional Model)",
        "data_classification": "modelled",
        "is_ml_corrected": False,
        "ml_note": "Raw NWP/CAMS modelled forecast. Local XGBoost bias correction is not yet trained or active.",
        "reference_time": datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc),
        "latitude": 12.9716,
        "longitude": 77.5946,
        "horizon_hours": 48,
        "total_points": 1,
        "points": [
            {
                "timestamp": datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc),
                "pm25": 35.2,
                "pm10": 42.1,
                "no2": 14.3,
                "so2": 5.1,
                "o3": 48.0,
                "co_mgm3": 0.45,
                "modelled_aqi": 59,
                "aqi_category": "Satisfactory",
                "dominant_pollutant": "PM2.5",
                "temperature_c": 20.5,
                "relative_humidity_pct": 70.0,
                "wind_speed_kmh": 7.5,
                "wind_direction_deg": 80.0,
                "boundary_layer_height_m": 310.0,
            }
        ],
        "error": None,
    }

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.forecasts.get_hourly_forecasts", AsyncMock(return_value=sample_forecast)):
            resp = client.get("/api/v1/forecasts/hourly?hours=48")
            assert resp.status_code == 200
            data = resp.json()
            assert data["data_classification"] == "modelled"
            assert data["measurement_semantics"] == "modelled_concentration"
            assert data["is_ml_corrected"] is False
            assert data["horizon_hours"] == 48
            assert data["total_points"] == 1
            assert data["points"][0]["pm25"] == 35.2
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_get_hourly_forecasts_rolling_window_aqi_vs_1h_refusal():
    """Verify modelled_aqi is None for 1h-only snapshots and computed only when 24h/8h rolling windows exist."""
    from datetime import timedelta
    from app.services.open_meteo_service import get_hourly_forecasts

    mock_db = MagicMock()
    mock_db.query.return_value.scalar.return_value = None
    now_hr = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    # Case A: Insufficient rolling history (only 3 hours) -> concentrations returned, modelled_aqi MUST be None
    short_times = [(now_hr + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(3)]
    short_payload = {
        "hourly": {
            "time": short_times,
            "pm2_5": [28.0, 30.0, 32.0],
            "pm10": [55.0, 60.0, 65.0],
            "nitrogen_dioxide": [20.0, 22.0, 24.0],
            "sulphur_dioxide": [5.0, 5.0, 5.0],
            "ozone": [40.0, 42.0, 44.0],
            "carbon_monoxide": [450.0, 460.0, 470.0],
        }
    }
    with patch("app.services.open_meteo_service.fetch_live_air_quality_payload", AsyncMock(return_value=short_payload)), \
         patch("app.services.open_meteo_service.fetch_live_weather_payload", AsyncMock(return_value={"hourly": {"time": []}})), \
         patch("app.services.open_meteo_service._persist_cams_forecasts", return_value=0):
        res_short = await get_hourly_forecasts(mock_db, hours=24)
        assert res_short["total_points"] == 3
        assert all(pt["modelled_aqi"] is None for pt in res_short["points"])
        assert all(pt["aqi_basis"] == "insufficient_rolling_window" for pt in res_short["points"])

    # Case B: Complete 24h trailing history -> modelled_aqi is validly computed via rolling CPCB windows
    full_times = [(now_hr - timedelta(hours=20 - h)).strftime("%Y-%m-%dT%H:%M") for h in range(24)]
    full_payload = {
        "hourly": {
            "time": full_times,
            "pm2_5": [30.0] * 24,   # 24h avg = 30.0 -> sub-index 50
            "pm10": [50.0] * 24,    # 24h avg = 50.0 -> sub-index 50
            "nitrogen_dioxide": [40.0] * 24,  # 24h avg = 40.0 -> sub-index 50
            "sulphur_dioxide": [10.0] * 24,
            "ozone": [50.0] * 24,
            "carbon_monoxide": [1000.0] * 24,  # 1.0 mg/m3 -> sub-index 50
        }
    }
    with patch("app.services.open_meteo_service.fetch_live_air_quality_payload", AsyncMock(return_value=full_payload)), \
         patch("app.services.open_meteo_service.fetch_live_weather_payload", AsyncMock(return_value={"hourly": {"time": []}})), \
         patch("app.services.open_meteo_service._persist_cams_forecasts", return_value=0):
        res_full = await get_hourly_forecasts(mock_db, hours=24)
        assert res_full["measurement_semantics"] == "modelled_concentration"
        assert res_full["points"][0]["modelled_aqi"] == 50
        assert res_full["points"][0]["aqi_category"] == "Good"
        assert res_full["points"][0]["aqi_basis"] == "rolling_cpcb_window"
