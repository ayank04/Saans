import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.schemas.overview import OverviewSummaryResponse
from app.schemas.station import StationListResponse, StationResponse, PollutantReading

client = TestClient(app)


def test_environmental_analysis_ventilation_coefficient():
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    mock_summary = OverviewSummaryResponse(
        active_stations_count=11,
        reporting_stations_count=10,
        pm25_average=70.0,
        pm10_average=90.0,
        citywide_aqi=90,
        aqi_category="Satisfactory",
        dominant_pollutant="PM10",
        pollutant_averages={"PM2.5": 70.0, "PM10": 90.0, "NO2": 42.0},
        sub_indices={"PM2.5": 70, "PM10": 90, "NO2": 42},
        pollutant_units={"PM2.5": "aqi_subindex", "PM10": "aqi_subindex", "NO2": "aqi_subindex"},
        measurement_semantics="cpcb_subindex",
        latest_observation_time=now - timedelta(hours=1),
        latest_ingestion_time=now,
        data_freshness_status="fresh",
        observation_age_hours=1.0,
        is_stale=False,
        source_provenance="CPCB / data.gov.in",
        data_classification="measured_subindex",
        can_calculate_aqi=True,
    )
    mock_weather = {
        "available": True,
        "temperature_c": 22.0,
        "relative_humidity_pct": 65.0,
        "wind_speed_kmh": 7.2,  # 2.0 m/s
        "wind_direction_deg": 90.0,
        "boundary_layer_height_m": 500.0,  # 2.0 * 500 = 1000.0 m2/s
        "source": "Open-Meteo Weather API",
        "data_classification": "modelled",
    }

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.intelligence.get_overview_summary", return_value=mock_summary), \
             patch("app.api.v1.intelligence.get_or_refresh_weather", AsyncMock(return_value=mock_weather)):
            resp = client.get("/api/v1/intelligence/analysis")
            assert resp.status_code == 200
            data = resp.json()
            assert data["ventilation_coefficient_m2_s"] == 1000.0
            assert "Poor" in data["ventilation_status"]
            assert data["measurement_semantics"] == "cpcb_subindex"
            assert data["pm25_pm10_ratio_semantics"] == "derived_concentration"
            # Inverted concentrations: PM2.5 sub=70 -> 42.0 ug/m3, PM10 sub=90 -> 90.0 ug/m3 => 42/90 = 0.47
            assert data["pm25_pm10_ratio"] == pytest.approx(0.47, abs=0.02)
            assert len(data["factors"]) >= 3
            # Ensure no fabricated percentages
            for f in data["factors"]:
                assert "42%" not in f["summary"]
    finally:
        app.dependency_overrides.clear()


def test_health_advisories_stale_warning():
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    mock_summary = OverviewSummaryResponse(
        active_stations_count=10,
        reporting_stations_count=8,
        pm25_average=70.0,
        pm10_average=110.0,
        citywide_aqi=133,
        aqi_category="Moderate",
        dominant_pollutant="PM2.5",
        pollutant_averages={"PM2.5": 133.0, "PM10": 107.0, "NO2": 25.0},
        sub_indices={"PM2.5": 133, "PM10": 107, "NO2": 25},
        pollutant_units={"PM2.5": "aqi_subindex", "PM10": "aqi_subindex", "NO2": "aqi_subindex"},
        measurement_semantics="cpcb_subindex",
        latest_observation_time=now - timedelta(hours=30),
        latest_ingestion_time=now - timedelta(hours=30),
        data_freshness_status="outdated",
        observation_age_hours=30.0,
        is_stale=True,
        source_provenance="CPCB / data.gov.in",
        data_classification="measured_subindex",
        can_calculate_aqi=True,
    )

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.intelligence.get_overview_summary", return_value=mock_summary):
            resp = client.get("/api/v1/health/advisories")
            assert resp.status_code == 200
            data = resp.json()
            assert data["is_stale"] is True
            pm25_w = next(w for w in data["pollutant_warnings"] if w["pollutant"] == "PM2.5")
            assert pm25_w["unit"] == "aqi_subindex"
            assert pm25_w["standard_limit"] is None
            assert pm25_w["ratio_pct"] is None
            assert pm25_w["measurement_semantics"] == "cpcb_subindex"
            assert data["data_freshness_status"] == "outdated"
            assert "OUTDATED" in data["stale_warning"]
            assert data["aqi_category"] == "Moderate"
            assert len(data["pollutant_warnings"]) >= 2
            assert any(w["pollutant"] == "PM2.5" and w["elevated"] is True and w["exceeds_standard"] is None for w in data["pollutant_warnings"])
    finally:
        app.dependency_overrides.clear()


def test_ward_coverage_sparse_honest_reporting():
    mock_db = MagicMock()
    mock_db.query.return_value.count.return_value = 0
    now = datetime.now(timezone.utc)
    mock_stations = StationListResponse(
        total=2,
        stations=[
            StationResponse(
                id="Silk Board",
                name="Silk Board, Bengaluru - KSPCB",
                source="cpcb_datagov",
                latitude=12.9173,
                longitude=77.6228,
                pollutants={"PM2.5": PollutantReading(code="PM2.5", value=55.0, unit="µg/m³", observation_timestamp=now)},
                aqi=92,
                aqi_category="Satisfactory",
                dominant_pollutant="PM2.5",
                can_calculate_aqi=True,
                last_updated=now,
            ),
            StationResponse(
                id="Hebbal",
                name="Hebbal, Bengaluru - KSPCB",
                source="cpcb_datagov",
                latitude=13.0292,
                longitude=77.5859,
                pollutants={"PM2.5": PollutantReading(code="PM2.5", value=45.0, unit="µg/m³", observation_timestamp=now)},
                aqi=75,
                aqi_category="Satisfactory",
                dominant_pollutant="PM2.5",
                can_calculate_aqi=True,
                last_updated=now,
            ),
        ],
        data_freshness_status="fresh",
        latest_observation_time=now,
    )

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.spatial.get_stations", return_value=mock_stations):
            resp = client.get("/api/v1/wards/coverage")
            assert resp.status_code == 200
            data = resp.json()
            assert data["has_official_boundaries"] is False
            assert data["kriging_operational"] is False
            assert data["active_stations_count"] == 2
            assert data["mean_nearest_neighbor_km"] > 10.0
            assert len(data["coverage_gaps"]) >= 1
    finally:
        app.dependency_overrides.clear()


def test_routes_compare_endpoint():
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    mock_stations = StationListResponse(
        total=2,
        stations=[
            StationResponse(
                id="Silk Board",
                name="Silk Board, Bengaluru - KSPCB",
                source="cpcb_datagov",
                latitude=12.9173,
                longitude=77.6228,
                pollutants={"PM2.5": PollutantReading(code="PM2.5", value=55.0, unit="µg/m³", observation_timestamp=now)},
                aqi=92,
                aqi_category="Satisfactory",
                dominant_pollutant="PM2.5",
                can_calculate_aqi=True,
                last_updated=now,
            ),
            StationResponse(
                id="Hebbal",
                name="Hebbal, Bengaluru - KSPCB",
                source="cpcb_datagov",
                latitude=13.0292,
                longitude=77.5859,
                pollutants={"PM2.5": PollutantReading(code="PM2.5", value=45.0, unit="µg/m³", observation_timestamp=now)},
                aqi=75,
                aqi_category="Satisfactory",
                dominant_pollutant="PM2.5",
                can_calculate_aqi=True,
                last_updated=now,
            ),
        ],
        data_freshness_status="fresh",
        latest_observation_time=now,
    )

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.spatial.get_stations", return_value=mock_stations):
            resp = client.get("/api/v1/routes/compare?origin=Silk+Board&destination=Hebbal")
            assert resp.status_code == 200
            data = resp.json()
            assert data["origin"] == "Silk Board"
            assert data["destination"] == "Hebbal"
            assert len(data["routes"]) == 2
            assert data["routes"][0]["approximate_distance_km"] > 0
            assert len(data["routes"][0]["nearby_stations"]) >= 1
    finally:
        app.dependency_overrides.clear()


def test_routes_compare_excludes_outdated_stations_from_corridor_mean():
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=44)
    mock_stations = StationListResponse(
        total=2,
        stations=[
            StationResponse(
                id="Silk Board",
                name="Silk Board, Bengaluru - KSPCB",
                source="cpcb_datagov",
                latitude=12.9173,
                longitude=77.6228,
                pollutants={"PM2.5": PollutantReading(code="PM2.5", value=80.0, unit="µg/m³", observation_timestamp=now)},
                aqi=167,
                aqi_category="Moderate",
                dominant_pollutant="PM2.5",
                can_calculate_aqi=True,
                last_updated=now,
                is_stale=False,
                data_freshness_status="fresh",
            ),
            StationResponse(
                id="Kasturi Nagar",
                name="Kasturi Nagar, Bengaluru - KSPCB",
                source="cpcb_datagov",
                latitude=13.0039,
                longitude=77.6642,
                pollutants={"PM2.5": PollutantReading(code="PM2.5", value=25.0, unit="µg/m³", observation_timestamp=old)},
                aqi=42,
                aqi_category="Good",
                dominant_pollutant="PM2.5",
                can_calculate_aqi=True,
                last_updated=old,
                is_stale=True,
                data_freshness_status="outdated",
            ),
        ],
        data_freshness_status="fresh",
        latest_observation_time=now,
    )

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v1.spatial.get_stations", return_value=mock_stations):
            resp = client.get("/api/v1/routes/compare?origin=Silk+Board&destination=Hebbal")
            assert resp.status_code == 200
            data = resp.json()
            alt_route = data["routes"][1]  # Alternate passes near Kasturi Nagar / Indiranagar
            assert "Kasturi Nagar, Bengaluru - KSPCB" in alt_route["notes"]
            assert alt_route["mean_nearby_aqi"] != 42.0
    finally:
        app.dependency_overrides.clear()
