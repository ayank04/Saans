"""add_openaq_provenance_columns

Revision ID: e7f2c9a1d412
Revises: d4e9a1c2b305
Create Date: 2026-12-06 11:35:00.000000

Adds nullable provider and OpenAQ sensor/location provenance columns to
monitoring_stations and station_measurements so OpenAQ physical concentration
records preserve exact provider, location ID, sensor ID, unit, and semantics
alongside CPCB telemetry without modifying historical rows.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e7f2c9a1d412'
down_revision: Union[str, Sequence[str], None] = 'd4e9a1c2b305'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('monitoring_stations', sa.Column('provider', sa.String(), nullable=True))
    op.add_column('station_measurements', sa.Column('source_location_id', sa.String(), nullable=True))
    op.add_column('station_measurements', sa.Column('source_sensor_id', sa.String(), nullable=True))
    op.add_column('station_measurements', sa.Column('source_provider', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('station_measurements', 'source_provider')
    op.drop_column('station_measurements', 'source_sensor_id')
    op.drop_column('station_measurements', 'source_location_id')
    op.drop_column('monitoring_stations', 'provider')
