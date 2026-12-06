"""add_measurement_semantics_provenance

Revision ID: d4e9a1c2b305
Revises: c5b1e84a2f10
Create Date: 2026-12-02 02:30:00.000000

Adds explicit measurement_semantics and source_resource_id columns so
CPCB sub-indices (resource 3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69),
Open-Meteo modelled concentrations, derived values, and citizen reports
cannot be conflated. Preserves all original numeric values and timestamps.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd4e9a1c2b305'
down_revision: Union[str, Sequence[str], None] = 'c5b1e84a2f10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CPCB_RESOURCE_ID = '3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69'


def upgrade() -> None:
    # 1. StationMeasurement: add nullable first so provenance backfill is strictly conditional on source
    op.add_column('station_measurements', sa.Column('measurement_semantics', sa.String(), nullable=True))
    op.add_column('station_measurements', sa.Column('source_resource_id', sa.String(), nullable=True))

    # Reclassify ONLY rows proven to originate from CPCB data.gov.in ingestion; never modify value or observation_timestamp.
    op.execute(
        sa.text(
            """
            UPDATE station_measurements
            SET measurement_semantics = 'cpcb_subindex',
                source_resource_id = :resource_id,
                unit = 'aqi_subindex'
            WHERE source = 'cpcb_datagov'
            """
        ).bindparams(resource_id=CPCB_RESOURCE_ID)
    )
    op.execute(
        sa.text(
            """
            UPDATE station_measurements
            SET measurement_semantics = 'unverified'
            WHERE measurement_semantics IS NULL
            """
        )
    )
    op.alter_column(
        'station_measurements',
        'measurement_semantics',
        existing_type=sa.String(),
        nullable=False,
        server_default='cpcb_subindex',
    )
    op.create_index(
        'idx_station_measurements_semantics',
        'station_measurements',
        ['measurement_semantics'],
        if_not_exists=True,
    )

    # 2. CAMSForecastData: physical modelled concentrations
    op.add_column(
        'cams_forecast_data',
        sa.Column(
            'measurement_semantics',
            sa.String(),
            nullable=False,
            server_default='modelled_concentration',
        ),
    )

    # 3. WeatherObservation: physical modelled meteorology
    op.add_column(
        'weather_observations',
        sa.Column(
            'measurement_semantics',
            sa.String(),
            nullable=False,
            server_default='modelled_meteorology',
        ),
    )

    # 4. PollutionReport: citizen-submitted observations
    op.add_column(
        'pollution_reports',
        sa.Column(
            'measurement_semantics',
            sa.String(),
            nullable=False,
            server_default='user_submitted',
        ),
    )


def downgrade() -> None:
    op.drop_column('pollution_reports', 'measurement_semantics')
    op.drop_column('weather_observations', 'measurement_semantics')
    op.drop_column('cams_forecast_data', 'measurement_semantics')
    op.drop_index('idx_station_measurements_semantics', table_name='station_measurements', if_exists=True)
    op.drop_column('station_measurements', 'source_resource_id')
    op.drop_column('station_measurements', 'measurement_semantics')
