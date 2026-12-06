import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
from sqlalchemy.exc import OperationalError

from app.main import app
from app.db.database import get_db
from app.models.schema import PollutionReport

client = TestClient(app)


def test_list_reports_success():
    mock_db = MagicMock()
    now = datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc)
    rep = PollutionReport(
        id=1,
        report_timestamp=now,
        location=WKTElement("POINT(77.6228 12.9173)", srid=4326),
        category="Garbage Burning",
        description="Visible leaf burning near Silk Board junction.",
        status="pending",
        created_at=now,
    )
    mock_db.query.return_value.count.return_value = 1
    mock_db.query.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [rep]

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        resp = client.get("/api/v1/reports")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["photo_upload_supported"] is False
        assert data["reports"][0]["category"] == "Garbage Burning"
        assert data["reports"][0]["status"] == "pending"
        assert data["reports"][0]["is_verified"] is False
        assert abs(data["reports"][0]["latitude"] - 12.9173) < 1e-4
    finally:
        app.dependency_overrides.clear()


def test_create_report_success():
    mock_db = MagicMock()
    now = datetime(2026, 12, 1, 17, 10, tzinfo=timezone.utc)

    def refresh_side_effect(obj):
        obj.id = 42
        obj.created_at = now

    mock_db.refresh.side_effect = refresh_side_effect

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        resp = client.post(
            "/api/v1/reports",
            json={
                "category": "Construction Dust",
                "description": "Uncovered demolition debris near metro pillar.",
                "latitude": 12.9716,
                "longitude": 77.5946,
                "location_label": "MG Road",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == 42
        assert data["status"] == "pending"
        assert data["is_verified"] is False
        assert data["data_classification"] == "user-submitted"
        assert "[MG Road]" in data["description"]
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_create_report_validation_error():
    resp = client.post(
        "/api/v1/reports",
        json={
            "category": "Invalid Category",
            "description": "Test",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    )
    assert resp.status_code == 422


def test_list_reports_db_error():
    mock_db = MagicMock()
    mock_db.query.side_effect = OperationalError("SELECT", {}, Exception("DB down"))

    def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db
    try:
        resp = client.get("/api/v1/reports")
        assert resp.status_code == 503
    finally:
        app.dependency_overrides.clear()
