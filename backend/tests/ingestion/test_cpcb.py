import pytest
from datetime import datetime, timezone
from app.ingestion.normalizers.cpcb_datagov import CPCBDataGovNormalizer

def test_cpcb_normalizer():
    raw_data = [
        {
            "station": "BTM Layout, Bengaluru - CPCB",
            "last_update": "26-09-2026 13:00:00",
            "latitude": "12.91",
            "longitude": "77.61",
            "pollutant_id": "PM2.5",
            "pollutant_avg": "45.2",
            "pollutant_unit": "μg/m³"
        },
        {
            "station": "BTM Layout, Bengaluru - CPCB",
            "last_update": "26-09-2026 13:00:00",
            "latitude": "12.91",
            "longitude": "77.61",
            "pollutant_id": "PM10",
            "pollutant_avg": "NA", # Should be ignored
            "pollutant_unit": "μg/m³"
        }
    ]
    
    normalizer = CPCBDataGovNormalizer()
    normalized = normalizer.normalize(raw_data)
    
    assert "monitoring_stations" in normalized
    assert "station_measurements" in normalized
    
    stations = normalized["monitoring_stations"]
    assert len(stations) == 1
    assert stations[0]["name"] == "BTM Layout, Bengaluru - CPCB"
    assert stations[0]["latitude"] == 12.91
    assert stations[0]["longitude"] == 77.61
    assert stations[0]["source"] == "cpcb_datagov"
    
    measurements = normalized["station_measurements"]
    assert len(measurements) == 1
    assert measurements[0]["pollutant_code"] == "PM2.5"
    assert measurements[0]["value"] == 45.2
    assert measurements[0]["source"] == "cpcb_datagov"

def test_cpcb_normalizer_real_api_format():
    raw_data = [
        {
            "country": "India",
            "state": "Karnataka",
            "city": "Bengaluru",
            "station": "Silk Board, Bengaluru - KSPCB",
            "last_update": "13-10-2026 18:00:00",
            "latitude": "12.9176",
            "longitude": "77.6234",
            "pollutant_id": "PM2.5",
            "min_value": "45",
            "max_value": "82",
            "avg_value": "64.5"
        },
        {
            "country": "India",
            "state": "Karnataka",
            "city": "Bengaluru",
            "station": "Silk Board, Bengaluru - KSPCB",
            "last_update": "13-10-2026 18:00:00",
            "latitude": "12.9176",
            "longitude": "77.6234",
            "pollutant_id": "CO",
            "min_value": "12",
            "max_value": "35",
            "avg_value": "24"
        },
        {
            "country": "India",
            "state": "Karnataka",
            "city": "Bengaluru",
            "station": "Silk Board, Bengaluru - KSPCB",
            "last_update": "13-10-2026 18:00:00",
            "latitude": "12.9176",
            "longitude": "77.6234",
            "pollutant_id": "OZONE",
            "min_value": "NA",
            "max_value": "NA",
            "avg_value": "NA"
        }
    ]
    
    normalizer = CPCBDataGovNormalizer()
    normalized = normalizer.normalize(raw_data)
    
    stations = normalized["monitoring_stations"]
    assert len(stations) == 1
    assert stations[0]["name"] == "Silk Board, Bengaluru - KSPCB"
    assert stations[0]["latitude"] == 12.9176
    assert stations[0]["longitude"] == 77.6234
    
    measurements = normalized["station_measurements"]
    assert len(measurements) == 2
    
    pm25 = next(m for m in measurements if m["pollutant_code"] == "PM2.5")
    assert pm25["value"] == 64.5
    assert pm25["unit"] == "aqi_subindex"
    assert pm25["measurement_semantics"] == "cpcb_subindex"
    assert pm25["source_resource_id"] == "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
    assert pm25["observation_timestamp"].year == 2026
    
    co = next(m for m in measurements if m["pollutant_code"] == "CO")
    assert co["value"] == 24.0
    assert co["unit"] == "aqi_subindex"
    assert co["measurement_semantics"] == "cpcb_subindex"


def test_cpcb_normalizer_low_co_stays_subindex_without_unit_heuristic():
    """Low CO reading (6) from 3b01bcb8 must remain cpcb_subindex / aqi_subindex, never inferred as mg/m3."""
    raw_data = [
        {
            "station": "Hebbal, Bengaluru - KSPCB",
            "last_update": "01-12-2026 22:00:00",
            "latitude": "13.0292",
            "longitude": "77.5859",
            "pollutant_id": "CO",
            "avg_value": "6",
        }
    ]
    normalized = CPCBDataGovNormalizer().normalize(raw_data)
    assert len(normalized["station_measurements"]) == 1
    rec = normalized["station_measurements"][0]
    assert rec["value"] == 6.0
    assert rec["unit"] == "aqi_subindex"
    assert rec["measurement_semantics"] == "cpcb_subindex"
    assert rec["source_resource_id"] == "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"


def test_cpcb_normalizer_records_all_exclusions_without_silently_discarding():
    raw_data = [
        {"station": "", "last_update": "13-10-2026 18:00:00", "pollutant_id": "PM2.5", "avg_value": "50"},
        {"station": "Test Stn", "last_update": "not-a-timestamp", "pollutant_id": "PM2.5", "avg_value": "50"},
        {"station": "Test Stn", "last_update": "13-10-2026 18:00:00", "pollutant_id": "PM2.5", "avg_value": "-12.5"},
        {"station": "Test Stn", "last_update": "13-10-2026 18:00:00", "pollutant_id": "PM10", "avg_value": "nan"},
        {"station": "Test Stn", "last_update": "13-10-2026 18:00:00", "pollutant_id": "NO2", "avg_value": "NA"},
        {"station": "Test Stn", "last_update": "13-10-2026 18:00:00", "pollutant_id": "PM2.5", "avg_value": "9999"},
        {"station": "Test Stn", "last_update": "13-10-2026 18:00:00", "pollutant_id": "LEAD", "avg_value": "0.5"},
        {"station": "Test Stn", "last_update": "13-10-2026 18:00:00", "pollutant_id": "PM2.5", "avg_value": "55.0"},
    ]

    normalizer = CPCBDataGovNormalizer()
    normalized = normalizer.normalize(raw_data)

    assert len(normalized["station_measurements"]) == 1
    assert normalized["station_measurements"][0]["value"] == 55.0
    assert len(normalized["excluded_records"]) == 7

    reasons = {r["reason"] for r in normalized["excluded_records"]}
    assert "missing_station_name" in reasons
    assert "missing_or_invalid_timestamp" in reasons
    assert "negative_value" in reasons
    assert "non_finite_value" in reasons
    assert "missing_or_na_value" in reasons
    assert "outlier_above_physical_ceiling" in reasons
    assert "unknown_pollutant" in reasons
    assert len(normalized["data_quality_warnings"]) == 7
