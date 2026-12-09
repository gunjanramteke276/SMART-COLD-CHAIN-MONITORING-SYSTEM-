"""Phase 5: Sensor devices and temperature/humidity readings.

Revision ID: 0004_phase5_sensors
Revises: 0003_phase4_audit
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_phase5_sensors"
down_revision = "0003_phase4_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sensor_devices",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_id", sa.String(length=36), nullable=False),
        sa.Column("device_code", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=24), nullable=False),
        sa.Column("is_online", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_type IN ('SIMULATED', 'HARDWARE')", name="ck_sensor_devices_source_type"),
        sa.ForeignKeyConstraint(["container_id"], ["containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("container_id"),
        sa.UniqueConstraint("device_code"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_sensor_devices_phc_id", "sensor_devices", ["phc_id"], unique=False)
    op.create_index("ix_sensor_devices_container_id", "sensor_devices", ["container_id"], unique=True)
    op.create_index("ix_sensor_devices_device_code", "sensor_devices", ["device_code"], unique=True)

    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_id", sa.String(length=36), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("humidity_pct", sa.Float(), nullable=False),
        sa.Column("door_open", sa.Boolean(), nullable=False),
        sa.Column("power_on", sa.Boolean(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["container_id"], ["containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["device_id"], ["sensor_devices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_sensor_readings_device_id", "sensor_readings", ["device_id"], unique=False)
    op.create_index("ix_sensor_readings_phc_id", "sensor_readings", ["phc_id"], unique=False)
    op.create_index("ix_sensor_readings_container_id", "sensor_readings", ["container_id"], unique=False)
    op.create_index("ix_sensor_readings_is_simulated", "sensor_readings", ["is_simulated"], unique=False)
    op.create_index("ix_sensor_readings_recorded_at", "sensor_readings", ["recorded_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sensor_readings_recorded_at", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_is_simulated", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_container_id", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_phc_id", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_device_id", table_name="sensor_readings")
    op.drop_table("sensor_readings")

    op.drop_index("ix_sensor_devices_device_code", table_name="sensor_devices")
    op.drop_index("ix_sensor_devices_container_id", table_name="sensor_devices")
    op.drop_index("ix_sensor_devices_phc_id", table_name="sensor_devices")
    op.drop_table("sensor_devices")
