from sqlalchemy import inspect
from app.models.schema import (
    CAMSForecastData,
    PollutionReport,
    StationMeasurement,
    WeatherObservation,
)
from app.ingestion.normalizers.cpcb_datagov import CPCBDataGovNormalizer


def test_schema_includes_measurement_semantics_and_provenance_columns():
    sm_cols = {c.name for c in inspect(StationMeasurement).columns}
    assert "measurement_semantics" in sm_cols
    assert "source_resource_id" in sm_cols

    cams_cols = {c.name for c in inspect(CAMSForecastData).columns}
    assert "measurement_semantics" in cams_cols

    weather_cols = {c.name for c in inspect(WeatherObservation).columns}
    assert "measurement_semantics" in weather_cols

    report_cols = {c.name for c in inspect(PollutionReport).columns}
    assert "measurement_semantics" in report_cols


def test_cpcb_ingestion_roundtrip_all_seven_pollutants_subindex_units():
    raw = [
        {
            "station": "Silk Board, Bengaluru - KSPCB",
            "last_update": "01-12-2026 22:00:00",
            "latitude": "12.9173",
            "longitude": "77.6228",
            "pollutant_id": p_id,
            "avg_value": val,
        }
        for p_id, val in [
            ("PM2.5", "95"),
            ("PM10", "94"),
            ("NO2", "42"),
            ("SO2", "11"),
            ("CO", "50"),
            ("OZONE", "46"),
            ("NH3", "4"),
        ]
    ]
    res = CPCBDataGovNormalizer().normalize(raw)
    meas = res["station_measurements"]
    assert len(meas) == 7
    assert all(m["unit"] == "aqi_subindex" for m in meas)
    assert all(m["measurement_semantics"] == "cpcb_subindex" for m in meas)
    assert all(m["source_resource_id"] == "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69" for m in meas)
