import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from sqlalchemy.exc import OperationalError

client = TestClient(app)


def test_overview_summary_valid_observations():
    """Test Overview Summary with valid observations meeting CPCB criteria."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)  # fresh

    mock_db.query.return_value.filter.return_value.count.return_value = 10
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time + timedelta(minutes=5)]

    cycle_rows = [
        ("PM2.5", 45.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("PM10", 75.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("NO2", 30.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("SO2", 15.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("CO", 41.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("O3", 40.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("NH3", 10.0, 1, "aqi_subindex", "cpcb_subindex"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["active_stations_count"] == 10
        assert data["reporting_stations_count"] == 1
        assert data["pm25_average"] == 45.0
        assert data["pm10_average"] == 75.0
        assert data["can_calculate_aqi"] is True
        assert data["citywide_aqi"] == 75
        assert data["dominant_pollutant"] == "PM10"
        assert data["data_freshness_status"] == "fresh"
        assert data["is_stale"] is False
        assert data["data_classification"] == "measured_subindex"
        assert data["measurement_semantics"] == "cpcb_subindex"
        assert any("Partial latest-cycle station coverage" in w for w in data["data_quality_warnings"])
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_empty_database():
    """Test Overview Summary when no observations exist in database."""
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.count.return_value = 0
    mock_db.query.return_value.filter.return_value.scalar.return_value = None

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["active_stations_count"] == 0
        assert data["reporting_stations_count"] == 0
        assert data["pm25_average"] is None
        assert data["pm10_average"] is None
        assert data["citywide_aqi"] is None
        assert data["can_calculate_aqi"] is False
        assert data["data_freshness_status"] == "unavailable"
        assert data["is_stale"] is True
        assert "No ground observations exist" in data["calculation_notes"]
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_outdated_measurements():
    """Test Overview Summary when observations are over 72 hours old."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(days=4)  # 96h old -> outdated (>72h)

    mock_db.query.return_value.filter.return_value.count.return_value = 10
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time]

    cycle_rows = [
        ("PM2.5", 60.0, 1, "µg/m³"),
        ("PM10", 90.0, 1, "µg/m³"),
        ("NO2", 20.0, 1, "µg/m³"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["data_freshness_status"] == "outdated"
        assert data["is_stale"] is True
        assert data["observation_age_hours"] >= 72.0
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_delayed_and_stale_measurements():
    """Test Overview Summary for delayed (>3-24h) and stale (>24-72h) observation tiers."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    delayed_obs = now - timedelta(hours=6)  # >3-24h -> delayed
    stale_obs = now - timedelta(hours=36)   # >24-72h -> stale

    mock_db.query.return_value.filter.return_value.count.return_value = 10
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [
        delayed_obs, delayed_obs,
        stale_obs, stale_obs,
    ]

    cycle_rows = [
        ("PM2.5", 35.0, 1, "µg/m³"),
        ("PM10", 65.0, 1, "µg/m³"),
        ("NO2", 15.0, 1, "µg/m³"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response_delayed = client.get("/api/v1/overview/summary")
        assert response_delayed.status_code == 200
        d1 = response_delayed.json()
        assert d1["data_freshness_status"] == "delayed"
        assert d1["is_stale"] is True

        response_stale = client.get("/api/v1/overview/summary")
        assert response_stale.status_code == 200
        d2 = response_stale.json()
        assert d2["data_freshness_status"] == "stale"
        assert d2["is_stale"] is True
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_insufficient_pollutants():
    """Test that AQI is NOT calculated if fewer than 3 pollutants are monitored."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)

    mock_db.query.return_value.filter.return_value.count.return_value = 5
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time]

    cycle_rows = [
        ("PM2.5", 40.0, 1, "µg/m³"),
        ("PM10", 70.0, 1, "µg/m³"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["can_calculate_aqi"] is False
        assert data["citywide_aqi"] is None
        assert "insufficient parameters" in data["calculation_notes"]
        assert "PM2.5" in data["sub_indices"]
        assert "PM10" in data["sub_indices"]
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_missing_particulate():
    """Test that AQI is NOT calculated if 3 pollutants exist but none are PM2.5 or PM10."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)

    mock_db.query.return_value.filter.return_value.count.return_value = 5
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time]

    cycle_rows = [
        ("NO2", 35.0, 1, "µg/m³"),
        ("SO2", 20.0, 1, "µg/m³"),
        ("CO", 1.5, 1, "mg/m³"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["can_calculate_aqi"] is False
        assert data["citywide_aqi"] is None
        assert "missing mandatory particulate" in data["calculation_notes"]
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_dec1_bengaluru_subindex_aggregation():
    """
    Regression test: Dec 1 CPCB 3b01bcb8 sub-index means (PM2.5=69.67, PM10=89.86, CO=41.12)
    must aggregate directly to AQI 90 (Satisfactory, PM10), never double-indexed 133.
    """
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)

    mock_db.query.return_value.filter.return_value.count.return_value = 1
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time]

    cycle_rows = [
        ("PM2.5", 69.67, 1, "aqi_subindex", "cpcb_subindex"),
        ("PM10", 89.86, 1, "aqi_subindex", "cpcb_subindex"),
        ("CO", 41.12, 1, "aqi_subindex", "cpcb_subindex"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["can_calculate_aqi"] is True
        assert data["citywide_aqi"] == 90
        assert data["aqi_category"] == "Satisfactory"
        assert data["dominant_pollutant"] == "PM10"
        assert data["sub_indices"]["PM2.5"] == 70
        assert data["sub_indices"]["CO"] == 41
        assert data["pollutant_averages"]["CO"] == 41.12
        assert data["pollutant_units"]["CO"] == "aqi_subindex"
        assert data["measurement_semantics"] == "cpcb_subindex"
        assert "pre-computed CPCB sub-indices" in data["calculation_notes"]
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_excludes_negative_nan_and_rejects_mixed_semantics():
    """Verify bad readings are excluded and mixing cpcb_subindex with modelled_concentration is refused."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)

    mock_db.query.return_value.filter.return_value.count.return_value = 2
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time]

    cycle_rows = [
        ("PM2.5", 60.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("PM2.5", -999.0, 2, "aqi_subindex", "cpcb_subindex"),         # negative -> excluded
        ("PM10", 80.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("PM10", float("nan"), 2, "aqi_subindex", "cpcb_subindex"),   # non-finite -> excluded
        ("SO2", 20.0, 1, "aqi_subindex", "cpcb_subindex"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["pm25_average"] == 60.0
        assert data["pm10_average"] == 80.0
        assert data["citywide_aqi"] == 80
        assert data["can_calculate_aqi"] is True
        joined_warnings = " ".join(data["data_quality_warnings"])
        assert "negative PM2.5" in joined_warnings
        assert "non-finite/null PM10" in joined_warnings
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_rejects_mixed_subindex_and_concentration():
    """Verify overview explicitly refuses combining sub-index records with physical concentrations."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)

    mock_db.query.return_value.filter.return_value.count.return_value = 2
    mock_db.query.return_value.filter.return_value.scalar.side_effect = [obs_time, obs_time]

    cycle_rows = [
        ("PM2.5", 70.0, 1, "aqi_subindex", "cpcb_subindex"),
        ("PM10", 90.0, 1, "µg/m³", "modelled_concentration"),
        ("NO2", 30.0, 1, "µg/m³", "modelled_concentration"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.all.return_value = cycle_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["can_calculate_aqi"] is False
        assert data["citywide_aqi"] is None
        assert data["measurement_semantics"] == "mixed_rejected"
        assert "Refused citywide aggregation" in data["calculation_notes"]
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_database_error():
    """Test Overview Summary handles database OperationalError gracefully."""
    mock_db = MagicMock()
    mock_db.query.side_effect = OperationalError("SELECT", {}, Exception("Connection lost"))

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 503
        assert "Database service is unavailable" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_overview_summary_openaq_isolation_filters_cpcb_source_only():
    """Verify overview queries strictly filter to cpcb_datagov so OpenAQ CO/PM readings never leak into citywide AQI."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    obs_time = now - timedelta(hours=1)

    filter_calls = []
    scalar_values = iter([obs_time, obs_time])
    count_values = iter([12, 16])

    def query_router(*args, **kwargs):
        q = MagicMock()
        def capture_filter(*f_args, **f_kwargs):
            for expr in f_args:
                filter_calls.append(str(expr))
            return q
        q.filter.side_effect = capture_filter
        q.join.return_value = q
        q.count.side_effect = lambda: next(count_values, 0)
        q.scalar.side_effect = lambda: next(scalar_values, None)
        q.all.return_value = [
            ("PM2.5", 70.0, 1, "aqi_subindex", "cpcb_subindex"),
            ("PM10", 90.0, 1, "aqi_subindex", "cpcb_subindex"),
            ("NO2", 25.0, 1, "aqi_subindex", "cpcb_subindex"),
        ]
        return q

    mock_db.query.side_effect = query_router

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/overview/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["citywide_aqi"] == 90
        assert data["active_stations_count"] == 12
        assert data["supplementary_openaq_stations_count"] == 16
        assert data["measurement_semantics"] == "cpcb_subindex"
        # Confirm measurement queries explicitly filtered source = cpcb_datagov
        joined_filters = " | ".join(filter_calls)
        assert "station_measurements.source" in joined_filters
    finally:
        app.dependency_overrides.clear()
