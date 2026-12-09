"""Phase 11: device keys and battery level for the ESP32.

Revision ID: 0008_phase11_devices
Revises: 0007_phase9_notifications
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0008_phase11_devices"
down_revision = "0007_phase9_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sensor_devices") as batch:
        batch.add_column(sa.Column("api_key_hash", sa.String(length=128), nullable=True))
        batch.add_column(sa.Column("api_key_prefix", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("api_key_created_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("firmware_version", sa.String(length=32), nullable=True))
        batch.create_index("ix_sensor_devices_api_key_prefix", ["api_key_prefix"], unique=False)

    with op.batch_alter_table("sensor_readings") as batch:
        batch.add_column(sa.Column("battery_pct", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("sensor_readings") as batch:
        batch.drop_column("battery_pct")

    with op.batch_alter_table("sensor_devices") as batch:
        batch.drop_index("ix_sensor_devices_api_key_prefix")
        batch.drop_column("firmware_version")
        batch.drop_column("api_key_created_at")
        batch.drop_column("api_key_prefix")
        batch.drop_column("api_key_hash")
