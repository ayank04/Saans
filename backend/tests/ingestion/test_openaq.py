import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.ingestion.normalizers.openaq import OpenAQNormalizer, OPENAQ_SEMANTICS
from app.ingestion.sources.openaq import OpenAQFetcher
from app.ingestion.exceptions import FetchError


def test_openaq_normalizer_v3_latest_and_deduplicates_legacy_sensors():
    """
    Verify OpenAQNormalizer parses OpenAQ v3 location.sensors + /latest sensorsId payloads,
    preserves physical units/provenance, and selects the latest sensor per pollutant.
    """
    raw_data = [
        {
            "location": {
                "id": 6975,
                "name": "Silk Board, Bengaluru - KSPCB",
                "coordinates": {"latitude": 12.917348, "longitude": 77.622813},
                "provider": {"name": "CPCB"},
                "sensors": [
                    {"id": 20156, "parameter": {"name": "pm25", "units": "µg/m³"}},
                    {"id": 12235285, "parameter": {"name": "pm25", "units": "µg/m³"}},
                    {"id": 12235282, "parameter": {"name": "no2", "units": "ppb"}},
                    {"id": 12235280, "parameter": {"name": "co", "units": "ppb"}},
                    {"id": 12235288, "parameter": {"name": "temperature", "units": "c"}},  # unsupported
                ],
            },
            "measurements": [
                {
                    "sensorsId": 20156,
                    "value": 55.0,
                    "datetime": {"utc": "2022-10-31T02:00:00Z"},  # stale duplicate sensor
                },
                {
                    "sensorsId": 12235285,
                    "value": 64.2,
                    "datetime": {"utc": "2026-12-05T17:30:00Z"},  # newer sensor -> wins
                },
                {
                    "sensorsId": 12235282,
                    "value": 32.9,
                    "datetime": {"utc": "2026-12-05T17:30:00Z"},
                },
                {
                    "sensorsId": 12235280,
                    "value": -1.5,  # negative -> excluded
                    "datetime": {"utc": "2026-12-05T17:30:00Z"},
                },
                {
                    "sensorsId": 12235288,
                    "value": 21.6,  # unsupported temperature -> ignored
                    "datetime": {"utc": "2026-12-05T17:30:00Z"},
                },
            ],
        }
    ]

    normalized = OpenAQNormalizer().normalize(raw_data)
    stations = normalized["monitoring_stations"]
    assert len(stations) == 1
    assert stations[0]["external_id"] == "openaq_6975"
    assert stations[0]["source"] == "openaq"
    assert stations[0]["provider"] == "CPCB"
    assert stations[0]["source_location_id"] == "6975"

    meas = {m["pollutant_code"]: m for m in normalized["station_measurements"]}
    assert set(meas.keys()) == {"PM2.5", "NO2"}

    pm25 = meas["PM2.5"]
    assert pm25["value"] == 64.2
    assert pm25["unit"] == "µg/m³"
    assert pm25["source_sensor_id"] == "12235285"
    assert pm25["source_location_id"] == "6975"
    assert pm25["source_provider"] == "CPCB"
    assert pm25["measurement_semantics"] == OPENAQ_SEMANTICS
    assert pm25["source"] == "openaq"
    assert pm25["observation_timestamp"] == datetime(2026, 12, 5, 17, 30, tzinfo=timezone.utc)

    no2 = meas["NO2"]
    assert no2["value"] == 32.9
    assert no2["unit"] == "ppb"
    assert no2["source_sensor_id"] == "12235282"


def test_openaq_normalizer_preserves_legacy_shape_and_rejects_missing_timestamps():
    """Verify backward-compatible parsing while refusing fabricated timestamps."""
    raw_data = [
        {
            "location": {
                "id": 6206921,
                "name": "Koramangala",
                "coordinates": {"latitude": 12.937, "longitude": 77.611},
                "provider": {"name": "AirGradient"},
            },
            "measurements": [
                {
                    "sensorsId": 15203555,
                    "parameter": {"name": "pm25"},
                    "value": 65.2,
                    "unit": "µg/m³",
                    "period": {"datetimeTo": "2026-12-06T05:00:00Z"},
                },
                {
                    "sensorsId": 999,
                    "parameter": {"name": "o3"},
                    "value": 42.0,
                    "unit": "µg/m³",
                    "period": {},  # missing timestamp -> excluded cleanly
                },
            ],
        }
    ]
    normalized = OpenAQNormalizer().normalize(raw_data)
    meas = normalized["station_measurements"]
    assert len(meas) == 1
    assert meas[0]["station_external_id"] == "openaq_6206921"
    assert meas[0]["value"] == 65.2
    assert meas[0]["source_provider"] == "AirGradient"
    assert meas[0]["measurement_semantics"] == "openaq_concentration"


@pytest.mark.asyncio
async def test_openaq_fetcher_skips_retired_locations_and_handles_auth_errors():
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    mock_locations_resp = MagicMock()
    mock_locations_resp.status_code = 200
    mock_locations_resp.raise_for_status = MagicMock()
    mock_locations_resp.json.return_value = {
        "results": [
            {
                "id": 412,
                "name": "Legacy 2018 Station",
                "datetimeLast": {"utc": "2018-02-22T02:45:00Z"},
                "sensors": [{"id": 1, "parameter": {"name": "pm25", "units": "µg/m³"}}],
            },
            {
                "id": 6206921,
                "name": "Koramangala",
                "datetimeLast": {"utc": now_iso},
                "sensors": [{"id": 15203555, "parameter": {"name": "pm25", "units": "µg/m³"}}],
            },
        ]
    }
    mock_latest_resp = MagicMock()
    mock_latest_resp.status_code = 200
    mock_latest_resp.json.return_value = {
        "results": [{"sensorsId": 15203555, "value": 65.2, "datetime": {"utc": now_iso}}]
    }

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[mock_locations_resp, mock_latest_resp])
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.ingestion.sources.openaq.settings") as mock_settings, \
         patch("app.ingestion.sources.openaq.httpx.AsyncClient", return_value=mock_client):
        mock_settings.OPENAQ_API_KEY = "test-key"
        mock_settings.OPENAQ_BENGALURU_BBOX = "77.35,12.75,77.85,13.20"
        mock_settings.OPENAQ_MAX_LOCATIONS = 25
        mock_settings.OPENAQ_LOCATION_MAX_AGE_DAYS = 60

        fetcher = OpenAQFetcher()
        res = await fetcher.fetch()
        assert len(res) == 1
        assert res[0]["location"]["id"] == 6206921
        assert len(res[0]["measurements"]) == 1

    # 401 Auth failure must raise FetchError
    mock_401 = MagicMock(status_code=401)
    mock_client_401 = AsyncMock()
    mock_client_401.get = AsyncMock(return_value=mock_401)
    mock_client_401.__aenter__ = AsyncMock(return_value=mock_client_401)
    mock_client_401.__aexit__ = AsyncMock(return_value=False)
    with patch("app.ingestion.sources.openaq.settings") as mock_settings, \
         patch("app.ingestion.sources.openaq.httpx.AsyncClient", return_value=mock_client_401):
        mock_settings.OPENAQ_API_KEY = "bad-key"
        mock_settings.OPENAQ_BENGALURU_BBOX = "77.35,12.75,77.85,13.20"
        mock_settings.OPENAQ_MAX_LOCATIONS = 25
        mock_settings.OPENAQ_LOCATION_MAX_AGE_DAYS = 60
        with pytest.raises(FetchError):
            await OpenAQFetcher().fetch()


def test_openaq_normalizer_flags_co_ppb_anomaly_missing_units_and_sensor_freshness_lag():
    """
    Verify audit rules:
    1. Unusually low CO (<20 ppb, parameter id=102) triggers unit anomaly warning without altering value/unit.
    2. Missing unit metadata marks 'unknown' instead of guessing 'µg/m³'.
    3. Fresh location.datetimeLast driven by non-pollutant telemetry does not mask stale target sensors (Bellandur pattern).
    4. Indoor owner metadata is flagged in warnings.
    """
    from app.ingestion.normalizers.openaq import evaluate_openaq_unit_warning

    assert evaluate_openaq_unit_warning("CO", 1.14, "ppb", sensor_id="12235356", param_id=102) is not None
    assert evaluate_openaq_unit_warning("CO", 350.0, "ppb", sensor_id="12235356", param_id=102) is None
    assert evaluate_openaq_unit_warning("CO", 1.14, "mg/m³", sensor_id="99", param_id=4) is None

    raw_data = [
        {
            "location": {
                "id": 5548,
                "name": "BTM Layout, Bengaluru - CPCB",
                "coordinates": {"latitude": 12.9135218, "longitude": 77.5950804},
                "provider": {"name": "CPCB"},
                "datetimeLast": {"utc": "2026-12-05T17:15:00Z"},
                "sensors": [
                    {"id": 12235356, "parameter": {"id": 102, "name": "co", "units": "ppb"}},
                    {"id": 12235361, "parameter": {"id": 2, "name": "pm25"}},  # missing units intentionally
                ],
            },
            "measurements": [
                {"sensorsId": 12235356, "value": 1.14, "datetime": {"utc": "2026-12-05T17:15:00Z"}},
                {"sensorsId": 12235361, "value": 33.84, "datetime": {"utc": "2026-12-05T17:15:00Z"}},
            ],
        },
        {
            "location": {
                "id": 6146655,
                "name": "Bellandur",
                "coordinates": {"latitude": 12.9178128, "longitude": 77.6955288},
                "provider": {"name": "AirGradient"},
                "owner": {"name": "Bangalore Indoor Test"},
                "datetimeLast": {"utc": "2026-12-06T06:00:00Z"},
                "sensors": [
                    {"id": 14754075, "parameter": {"id": 2, "name": "pm25", "units": "µg/m³"}},
                ],
            },
            "measurements": [
                {"sensorsId": 14754075, "value": 133.28, "datetime": {"utc": "2025-12-10T06:00:00Z"}},
            ],
        },
    ]

    normalized = OpenAQNormalizer().normalize(raw_data)
    meas = {(m["station_external_id"], m["pollutant_code"]): m for m in normalized["station_measurements"]}

    # Value and unit preserved verbatim (zero silent conversion)
    co_rec = meas[("openaq_5548", "CO")]
    assert co_rec["value"] == 1.14
    assert co_rec["unit"] == "ppb"

    pm25_missing_unit = meas[("openaq_5548", "PM2.5")]
    assert pm25_missing_unit["unit"] == "unknown"

    joined_warnings = " ".join(normalized["data_quality_warnings"])
    assert "questionable_unit_flagged" in joined_warnings
    assert "missing_unit_metadata" in joined_warnings
    assert "location_vs_sensor_freshness_lag" in joined_warnings
    assert "indoor_owner_flagged" in joined_warnings
