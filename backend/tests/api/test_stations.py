import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import app
from app.db.database import get_db
from app.models.schema import MonitoringStation, StationMeasurement, Pollutant
from geoalchemy2.elements import WKTElement

client = TestClient(app)


def test_health_check():
    """Verify health endpoint is preserved and returns ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "saans-backend"


def test_get_stations_empty_state():
    """Test GET /api/v1/stations when database has zero stations."""
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.count.return_value = 0

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["stations"] == []
        assert data["is_live"] is True
    finally:
        app.dependency_overrides.clear()


def test_get_stations_with_data_and_pollutants():
    """Test GET /api/v1/stations returning valid stations and joined pollutants."""
    mock_db = MagicMock()
    
    # Mock station
    station = MonitoringStation(
        id=1,
        external_id="btm_layout_cpcb",
        name="BTM Layout, Bengaluru - CPCB",
        source="cpcb_datagov",
        location=WKTElement("POINT(77.61 12.91)", srid=4326),
        is_active=1,
        updated_at=datetime(2026, 10, 13, 18, 0, 0, tzinfo=timezone.utc)
    )

    # Mock pollutant reading
    meas = StationMeasurement(
        id=10,
        station_id=1,
        pollutant_id=1,
        observation_timestamp=datetime(2026, 10, 13, 18, 0, 0, tzinfo=timezone.utc),
        value=55.4,
        unit="μg/m³",
        source="cpcb_datagov"
    )

    # Setup mock returns
    # Count query
    mock_db.query.return_value.filter.return_value.count.return_value = 1
    # Stations select query
    mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [station]
    # Measurements join query
    mock_db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = [(meas, "PM2.5")]

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["stations"]) == 1
        
        st = data["stations"][0]
        assert st["id"] == "btm_layout_cpcb"
        assert st["name"] == "BTM Layout, Bengaluru - CPCB"
        assert st["source"] == "cpcb_datagov"
        assert st["latitude"] == pytest.approx(12.91, 0.001)
        assert st["longitude"] == pytest.approx(77.61, 0.001)
        assert "PM2.5" in st["pollutants"]
        assert st["pollutants"]["PM2.5"]["value"] == 55.4
        assert st["pollutants"]["PM2.5"]["unit"] == "μg/m³"
        assert st["is_live"] is True
    finally:
        app.dependency_overrides.clear()


def test_get_stations_missing_coordinates():
    """Test station with null/missing coordinates handles safely without error."""
    mock_db = MagicMock()
    
    station_no_geo = MonitoringStation(
        id=2,
        external_id="unknown_location_stn",
        name="Unknown Station",
        source="cpcb_datagov",
        location=None,
        is_active=1,
        updated_at=datetime(2026, 10, 13, 18, 0, 0, tzinfo=timezone.utc)
    )

    mock_db.query.return_value.filter.return_value.count.return_value = 1
    mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [station_no_geo]
    mock_db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = []

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations")
        assert response.status_code == 200
        data = response.json()
        assert len(data["stations"]) == 1
        st = data["stations"][0]
        assert st["latitude"] is None
        assert st["longitude"] is None
        assert st["pollutants"] == {}
    finally:
        app.dependency_overrides.clear()


def test_get_stations_database_error():
    """Test 503 response when database raises an OperationalError."""
    mock_db = MagicMock()
    mock_db.query.side_effect = OperationalError("connection refused", {}, None)

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations")
        assert response.status_code == 503
        assert "Database service unavailable" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_get_station_by_id_not_found():
    """Test 404 response when station ID does not exist."""
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = None

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        response = client.get("/api/v1/stations/nonexistent_id")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_get_stations_flags_outdated_negative_and_co_subindex_warnings():
    """Verify per-station staleness, >24h parameter exclusion, negative rejection, and CO provenance."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    old_ts = now - timedelta(days=5)
    much_older_ts = now - timedelta(days=10)

    station = MonitoringStation(
        id=3,
        external_id="kasturi_nagar",
        name="Kasturi Nagar, Bengaluru - KSPCB",
        source="cpcb_datagov",
        location=WKTElement("POINT(77.66 13.00)", srid=4326),
        is_active=1,
        updated_at=old_ts,
    )
    meas_records = [
        (StationMeasurement(station_id=3, observation_timestamp=old_ts, value=95.0, unit="aqi_subindex", source="cpcb_datagov", measurement_semantics="cpcb_subindex"), "PM2.5"),
        (StationMeasurement(station_id=3, observation_timestamp=old_ts, value=94.0, unit="aqi_subindex", source="cpcb_datagov", measurement_semantics="cpcb_subindex"), "PM10"),
        (StationMeasurement(station_id=3, observation_timestamp=old_ts, value=50.0, unit="aqi_subindex", source="cpcb_datagov", measurement_semantics="cpcb_subindex"), "CO"),
        (StationMeasurement(station_id=3, observation_timestamp=old_ts, value=-10.0, unit="aqi_subindex", source="cpcb_datagov", measurement_semantics="cpcb_subindex"), "SO2"),
        (StationMeasurement(station_id=3, observation_timestamp=much_older_ts, value=25.0, unit="aqi_subindex", source="cpcb_datagov", measurement_semantics="cpcb_subindex"), "NO2"),
    ]

    mock_db.query.return_value.filter.return_value.count.return_value = 1
    mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [station]
    mock_db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = meas_records

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        resp = client.get("/api/v1/stations")
        assert resp.status_code == 200
        st = resp.json()["stations"][0]
        assert st["data_freshness_status"] == "outdated"
        assert st["is_stale"] is True
        assert st["measurement_semantics"] == "cpcb_subindex"
        assert st["pollutants"]["CO"]["value"] == 50.0
        assert st["pollutants"]["CO"]["unit"] == "aqi_subindex"
        assert st["aqi"] == 95
        assert st["aqi_category"] == "Satisfactory"
        assert st["dominant_pollutant"] == "PM2.5"
        assert "SO2" not in st["pollutants"]
        assert st["can_calculate_aqi"] is True
        joined_warnings = " ".join(st["data_quality_warnings"])
        assert "OUTDATED" in joined_warnings
        assert "Excluded negative SO2" in joined_warnings
        assert "Excluded NO2" in joined_warnings
        assert "0-500 scale" in st["aqi_notes"]
    finally:
        app.dependency_overrides.clear()


def test_get_stations_openaq_preserves_physical_units_and_excludes_from_aqi():
    """Verify OpenAQ stations preserve raw physical units, provider, sensor_id, and never compute CPCB NAQI."""
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    openaq_st = MonitoringStation(
        id=99,
        external_id="openaq_6206921",
        name="Koramangala",
        source="openaq",
        provider="AirGradient",
        location=WKTElement("POINT(77.61159 12.93702)", srid=4326),
        is_active=1,
        updated_at=now,
    )
    meas_records = [
        (
            StationMeasurement(
                station_id=99,
                observation_timestamp=now,
                value=65.2,
                unit="µg/m³",
                source="openaq",
                measurement_semantics="openaq_concentration",
                source_location_id="6206921",
                source_sensor_id="15203555",
                source_provider="AirGradient",
            ),
            "PM2.5",
        ),
        (
            StationMeasurement(
                station_id=99,
                observation_timestamp=now,
                value=32.9,
                unit="ppb",
                source="openaq",
                measurement_semantics="openaq_concentration",
                source_location_id="6206921",
                source_sensor_id="15203556",
                source_provider="AirGradient",
            ),
            "NO2",
        ),
    ]

    mock_db.query.return_value.filter.return_value.count.return_value = 1
    mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [openaq_st]
    mock_db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = meas_records

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        resp = client.get("/api/v1/stations?source=openaq")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["openaq_count"] == 1
        st = payload["stations"][0]
        assert st["source"] == "openaq"
        assert st["provider"] == "AirGradient"
        assert st["source_location_id"] == "6206921"
        assert st["measurement_semantics"] == "openaq_concentration"
        assert st["aqi"] is None
        assert st["can_calculate_aqi"] is False
        assert "excluded from CPCB citywide NAQI" in st["aqi_notes"]
        assert st["pollutants"]["PM2.5"]["value"] == 65.2
        assert st["pollutants"]["PM2.5"]["unit"] == "µg/m³"
        assert st["pollutants"]["PM2.5"]["sensor_id"] == "15203555"
        assert st["pollutants"]["NO2"]["unit"] == "ppb"
        assert st["openaq_station_type"] == "community_monitor"
        assert st["mirrors_station_id"] is None
    finally:
        app.dependency_overrides.clear()


def test_get_stations_openaq_per_sensor_freshness_co_unit_warning_and_mirror_disclosure():
    """
    Verify:
    1. Per-sensor freshness exposes outdated lagging sensors even when other sensors at the station are fresh.
    2. Unusually low CO (<20 ppb) populates PollutantReading.unit_warning and StationResponse.data_quality_warnings without converting value/unit.
    3. OpenAQ CPCB mirrors disclose mirrors_station_id and distinct_physical_stations_count vs independent AirGradient community monitors.
    """
    mock_db = MagicMock()
    now = datetime.now(timezone.utc)
    recent_ts = now - timedelta(hours=1)
    outdated_ts = now - timedelta(days=45)

    primary_btm = MonitoringStation(
        id=1,
        external_id="BTM Layout, Bengaluru - CPCB",
        name="BTM Layout, Bengaluru - CPCB",
        source="cpcb_datagov",
        location=WKTElement("POINT(77.59508 12.91352)", srid=4326),
        is_active=1,
        updated_at=recent_ts,
    )
    openaq_btm = MonitoringStation(
        id=2,
        external_id="openaq_5548",
        name="BTM Layout, Bengaluru - CPCB",
        source="openaq",
        provider="CPCB",
        location=WKTElement("POINT(77.59508 12.91352)", srid=4326),
        is_active=1,
        updated_at=recent_ts,
    )
    openaq_airgradient = MonitoringStation(
        id=3,
        external_id="openaq_6206921",
        name="Koramangala",
        source="openaq",
        provider="AirGradient",
        location=WKTElement("POINT(77.61159 12.93702)", srid=4326),
        is_active=1,
        updated_at=recent_ts,
    )

    meas_records = [
        (
            StationMeasurement(
                station_id=1,
                observation_timestamp=recent_ts,
                value=80.0,
                unit="aqi_subindex",
                source="cpcb_datagov",
                measurement_semantics="cpcb_subindex",
            ),
            "PM2.5",
        ),
        (
            StationMeasurement(
                station_id=2,
                observation_timestamp=recent_ts,
                value=33.84,
                unit="µg/m³",
                source="openaq",
                measurement_semantics="openaq_concentration",
                source_location_id="5548",
                source_sensor_id="12235361",
                source_provider="CPCB",
            ),
            "PM2.5",
        ),
        (
            StationMeasurement(
                station_id=2,
                observation_timestamp=recent_ts,
                value=1.14,
                unit="ppb",
                source="openaq",
                measurement_semantics="openaq_concentration",
                source_location_id="5548",
                source_sensor_id="12235356",
                source_provider="CPCB",
            ),
            "CO",
        ),
        (
            StationMeasurement(
                station_id=2,
                observation_timestamp=outdated_ts,
                value=17.59,
                unit="ppb",
                source="openaq",
                measurement_semantics="openaq_concentration",
                source_location_id="5548",
                source_sensor_id="12235363",
                source_provider="CPCB",
            ),
            "SO2",
        ),
        (
            StationMeasurement(
                station_id=3,
                observation_timestamp=recent_ts,
                value=58.2,
                unit="µg/m³",
                source="openaq",
                measurement_semantics="openaq_concentration",
                source_location_id="6206921",
                source_sensor_id="15203555",
                source_provider="AirGradient",
            ),
            "PM2.5",
        ),
    ]

    mock_db.query.return_value.filter.return_value.count.return_value = 3
    mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
        primary_btm,
        openaq_btm,
        openaq_airgradient,
    ]
    mock_db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = meas_records

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        resp = client.get("/api/v1/stations")
        assert resp.status_code == 200
        payload = resp.json()

        assert payload["cpcb_count"] == 1
        assert payload["openaq_count"] == 2
        assert payload["openaq_reference_mirror_count"] == 1
        assert payload["openaq_overlaps_primary_count"] == 1
        assert payload["openaq_community_count"] == 1
        assert payload["distinct_physical_stations_count"] == 2

        by_id = {st["id"]: st for st in payload["stations"]}

        btm_mirror = by_id["openaq_5548"]
        assert btm_mirror["openaq_station_type"] == "reference_mirror"
        assert btm_mirror["mirrors_station_id"] == "BTM Layout, Bengaluru - CPCB"
        assert btm_mirror["data_freshness_status"] == "fresh"  # newest sensor is 1h old
        assert btm_mirror["pollutants"]["PM2.5"]["is_stale"] is False
        assert btm_mirror["pollutants"]["SO2"]["is_stale"] is True
        assert btm_mirror["pollutants"]["SO2"]["data_freshness_status"] == "outdated"
        assert btm_mirror["pollutants"]["CO"]["value"] == 1.14
        assert btm_mirror["pollutants"]["CO"]["unit"] == "ppb"
        assert btm_mirror["pollutants"]["CO"]["unit_warning"] is not None
        joined_warnings = " ".join(btm_mirror["data_quality_warnings"])
        assert "Per-sensor staleness: SO2" in joined_warnings
        assert "possible upstream OpenAQ mg/m³ or ppm unit mislabeling" in joined_warnings

        comm = by_id["openaq_6206921"]
        assert comm["openaq_station_type"] == "community_monitor"
        assert comm["mirrors_station_id"] is None
    finally:
        app.dependency_overrides.clear()
