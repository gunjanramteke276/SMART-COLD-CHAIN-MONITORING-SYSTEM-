"""Phase 7: Alerts, risk assessments and precautionary actions.

Revision ID: 0006_phase7_alerts
Revises: 0005_phase6_ml
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_phase7_alerts"
down_revision = "0005_phase6_ml"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alerts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_id", sa.String(length=36), nullable=False),
        sa.Column("alert_type", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("reading_id", sa.String(length=36), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "alert_type IN ('TEMPERATURE_HIGH', 'TEMPERATURE_LOW', 'DOOR_OPEN', 'POWER_LOSS', 'SENSOR_OFFLINE')",
            name="ck_alerts_alert_type",
        ),
        sa.CheckConstraint("severity IN ('WARNING', 'CRITICAL')", name="ck_alerts_severity"),
        sa.CheckConstraint("status IN ('OPEN', 'ACKNOWLEDGED')", name="ck_alerts_status"),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["container_id"], ["containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reading_id"], ["sensor_readings.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_alerts_phc_id", "alerts", ["phc_id"], unique=False)
    op.create_index("ix_alerts_container_id", "alerts", ["container_id"], unique=False)
    op.create_index("ix_alerts_alert_type", "alerts", ["alert_type"], unique=False)
    op.create_index("ix_alerts_status", "alerts", ["status"], unique=False)
    op.create_index("ix_alerts_opened_at", "alerts", ["opened_at"], unique=False)

    op.create_table(
        "risk_assessments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_id", sa.String(length=36), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("reasons", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("level IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL')", name="ck_risk_assessments_level"),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="ck_risk_assessments_score"),
        sa.ForeignKeyConstraint(["container_id"], ["containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_risk_assessments_phc_id", "risk_assessments", ["phc_id"], unique=False)
    op.create_index("ix_risk_assessments_container_id", "risk_assessments", ["container_id"], unique=False)
    op.create_index("ix_risk_assessments_created_at", "risk_assessments", ["created_at"], unique=False)

    op.create_table(
        "precautionary_actions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("action_code", sa.String(length=48), nullable=False),
        sa.Column("instruction", sa.String(length=500), nullable=False),
        sa.Column("is_done", sa.Boolean(), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("done_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["alert_id"], ["alerts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["done_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_precautionary_actions_alert_id", "precautionary_actions", ["alert_id"], unique=False)
    op.create_index("ix_precautionary_actions_is_done", "precautionary_actions", ["is_done"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_precautionary_actions_is_done", table_name="precautionary_actions")
    op.drop_index("ix_precautionary_actions_alert_id", table_name="precautionary_actions")
    op.drop_table("precautionary_actions")

    op.drop_index("ix_risk_assessments_created_at", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_container_id", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_phc_id", table_name="risk_assessments")
    op.drop_table("risk_assessments")

    op.drop_index("ix_alerts_opened_at", table_name="alerts")
    op.drop_index("ix_alerts_status", table_name="alerts")
    op.drop_index("ix_alerts_alert_type", table_name="alerts")
    op.drop_index("ix_alerts_container_id", table_name="alerts")
    op.drop_index("ix_alerts_phc_id", table_name="alerts")
    op.drop_table("alerts")
