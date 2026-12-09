"""Phase 6: ML temperature predictions table.

Revision ID: 0005_phase6_ml
Revises: 0004_phase5_sensors
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0005_phase6_ml"
down_revision = "0004_phase5_sensors"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ml_predictions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_id", sa.String(length=36), nullable=False),
        sa.Column("current_temp_c", sa.Float(), nullable=False),
        sa.Column("predicted_temp_c", sa.Float(), nullable=False),
        sa.Column("predicted_fluctuation_c", sa.Float(), nullable=False),
        sa.Column("horizon_minutes", sa.Integer(), nullable=False),
        sa.Column("confidence_low_c", sa.Float(), nullable=True),
        sa.Column("confidence_high_c", sa.Float(), nullable=True),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False),
        sa.Column("mae", sa.Float(), nullable=True),
        sa.Column("rmse", sa.Float(), nullable=True),
        sa.Column("is_simulated_data", sa.Boolean(), nullable=False),
        sa.Column("predicted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["container_id"], ["containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_ml_predictions_phc_id", "ml_predictions", ["phc_id"], unique=False)
    op.create_index("ix_ml_predictions_container_id", "ml_predictions", ["container_id"], unique=False)
    op.create_index("ix_ml_predictions_predicted_at", "ml_predictions", ["predicted_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ml_predictions_predicted_at", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_container_id", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_phc_id", table_name="ml_predictions")
    op.drop_table("ml_predictions")
