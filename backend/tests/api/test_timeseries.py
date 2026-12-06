import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.models.schema import MonitoringStation, StationMeasurement, Pollutant
from sqlalchemy.exc import OperationalError

client = TestClient(app)

class DummyRecord:
    def __init__(self, obs_time, code, unit, val, measurement_semantics="cpcb_subindex"):
        self.observation_timestamp = obs_time
        self.code = code
        self.unit = unit
        self.value = val
        self.measurement_semantics = measurement_semantics


def test_timeseries_valid_hourly_aggregation():
    """Test Timeseries with valid observations grouped into hourly intervals."""
    mock_db = MagicMock()
    t1 = datetime(2026, 11, 29, 8, 15, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 29, 8, 45, tzinfo=timezone.utc)
    t3 = datetime(2026, 11, 29, 9, 30, tzinfo=timezone.utc)

    # 2 observations in hour 08:00 (vals 50, 60 -> avg 55.0), 1 in hour 09:00 (val 40 -> avg 40.0)
    raw_rows = [
        DummyRecord(t1, "PM2.5", "µg/m³", 50.0),
        DummyRecord(t2, "PM2.5", "µg/m³", 60.0),
        DummyRecord(t3, "PM2.5", "µg/m³", 40.0),
    ]

    mock_db.query.return_value.join.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = raw_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?pollutant=PM2.5&hours=24")
        assert response.status_code == 200
        data = response.json()
        assert data["pollutant"] == "PM2.5"
        assert data["total_points"] == 2
        assert len(data["series"]) == 2

        # Point 1 (08:00)
        p1 = data["series"][0]
        assert p1["average_value"] == 55.0
        assert p1["min_value"] == 50.0
        assert p1["max_value"] == 60.0
        assert p1["sample_count"] == 2
        assert p1["pollutant_code"] == "PM2.5"

        # Point 2 (09:00)
        p2 = data["series"][1]
        assert p2["average_value"] == 40.0
        assert p2["sample_count"] == 1

        assert data["data_classification"] == "measured_subindex"
        assert data["measurement_semantics"] == "cpcb_subindex"
        assert "Successfully aggregated" in data["explanation"]
    finally:
        app.dependency_overrides.clear()


def test_timeseries_raw_aggregation():
    """Test Timeseries with raw aggregation returns individual observations."""
    mock_db = MagicMock()
    t1 = datetime(2026, 11, 29, 8, 15, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 29, 8, 45, tzinfo=timezone.utc)

    raw_rows = [
        DummyRecord(t1, "PM10", "µg/m³", 80.0),
        DummyRecord(t2, "PM10", "µg/m³", 90.0),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = raw_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?pollutant=PM10&aggregate=raw")
        assert response.status_code == 200
        data = response.json()
        assert data["aggregation"] == "raw"
        assert data["total_points"] == 2
        assert len(data["series"]) == 2
        assert data["series"][0]["average_value"] == 80.0
        assert data["series"][1]["average_value"] == 90.0
    finally:
        app.dependency_overrides.clear()


def test_timeseries_empty_range():
    """Test Timeseries returns empty series with explicit explanation when no observations exist."""
    mock_db = MagicMock()
    mock_db.query.return_value.join.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = []

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?pollutant=PM2.5&hours=12")
        assert response.status_code == 200
        data = response.json()
        assert data["total_points"] == 0
        assert data["series"] == []
        assert "No ground observations found for 'PM2.5'" in data["explanation"]
    finally:
        app.dependency_overrides.clear()


def test_timeseries_station_filtering():
    """Test Timeseries filters by station and resolves station name."""
    mock_db = MagicMock()
    station = MonitoringStation(id=5, external_id="peenya_cpcb", name="Peenya, Bengaluru - CPCB")
    mock_db.query.return_value.filter.return_value.first.return_value = station

    raw_rows = [
        DummyRecord(datetime(2026, 11, 29, 8, 0, tzinfo=timezone.utc), "SO2", "µg/m³", 12.0)
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = raw_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?station_id=peenya_cpcb&pollutant=SO2")
        assert response.status_code == 200
        data = response.json()
        assert data["station_id"] == 5
        assert data["station_name"] == "Peenya, Bengaluru - CPCB"
        assert data["total_points"] == 1
    finally:
        app.dependency_overrides.clear()


def test_timeseries_station_not_found():
    """Test Timeseries returns 404 when station does not exist."""
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = None

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?station_id=unknown_station_99")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_timeseries_invalid_time_range():
    """Test Timeseries returns 400 when start_time > end_time."""
    start = "2026-11-29T15:00:00Z"
    end = "2026-11-29T10:00:00Z"
    response = client.get(f"/api/v1/stations/timeseries?start_time={start}&end_time={end}")
    assert response.status_code == 400
    assert "start_time cannot be greater than end_time" in response.json()["detail"]


def test_timeseries_database_error():
    """Test Timeseries handles database OperationalError gracefully."""
    mock_db = MagicMock()
    mock_db.query.side_effect = OperationalError("SELECT", {}, Exception("Connection lost"))

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries")
        assert response.status_code == 503
        assert "Database service unavailable" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_timeseries_preserves_cpcb_subindex_and_excludes_negative():
    """Verify CO timeseries preserves CPCB sub-index values/units without mg/m3 heuristic and rejects negative values."""
    mock_db = MagicMock()
    t1 = datetime(2026, 12, 1, 16, 15, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc)

    raw_rows = [
        DummyRecord(t1, "CO", "aqi_subindex", 50.0, "cpcb_subindex"),
        DummyRecord(t2, "CO", "aqi_subindex", -4.0, "cpcb_subindex"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = raw_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?pollutant=CO&hours=24")
        assert response.status_code == 200
        data = response.json()
        assert data["total_points"] == 1
        assert data["measurement_semantics"] == "cpcb_subindex"
        assert data["series"][0]["average_value"] == 50.0
        assert data["series"][0]["sample_count"] == 1
        assert data["series"][0]["unit"] == "aqi_subindex"
        assert "Excluded 1 negative/non-finite" in data["explanation"]
    finally:
        app.dependency_overrides.clear()


def test_timeseries_rejects_mixed_semantics():
    """Verify timeseries refuses combining cpcb_subindex and modelled_concentration rows."""
    mock_db = MagicMock()
    t1 = datetime(2026, 12, 1, 16, 0, tzinfo=timezone.utc)
    raw_rows = [
        DummyRecord(t1, "PM2.5", "aqi_subindex", 70.0, "cpcb_subindex"),
        DummyRecord(t1, "PM2.5", "µg/m³", 42.0, "modelled_concentration"),
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = raw_rows

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/timeseries?pollutant=PM2.5&hours=24")
        assert response.status_code == 200
        data = response.json()
        assert data["total_points"] == 0
        assert data["series"] == []
        assert data["measurement_semantics"] == "mixed_rejected"
        assert "Refused timeseries aggregation" in data["explanation"]
    finally:
        app.dependency_overrides.clear()
