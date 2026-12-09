"""Phase 2 core management: PHC extensions, vaccine master, containers, and inventory.

Revision ID: 0002_phase2_core
Revises: 0001_phase1_auth
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_phase2_core"
down_revision = "0001_phase1_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("phcs") as batch_op:
        batch_op.add_column(sa.Column("address", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("contact_phone", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "vaccine_master",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("manufacturer", sa.String(length=150), nullable=True),
        sa.Column("doses_per_vial", sa.Integer(), nullable=False),
        sa.Column("is_freeze_sensitive", sa.Boolean(), nullable=False),
        sa.Column("is_heat_sensitive", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_vaccine_master_code", "vaccine_master", ["code"], unique=True)
    op.create_index("ix_vaccine_master_category", "vaccine_master", ["category"], unique=False)

    op.create_table(
        "vaccine_storage_requirements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("vaccine_id", sa.String(length=36), nullable=False),
        sa.Column("min_temp_c", sa.Float(), nullable=False),
        sa.Column("max_temp_c", sa.Float(), nullable=False),
        sa.Column("ideal_temp_c", sa.Float(), nullable=True),
        sa.Column("min_humidity_pct", sa.Float(), nullable=True),
        sa.Column("max_humidity_pct", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["vaccine_id"], ["vaccine_master.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("vaccine_id"),
        mysql_charset="utf8mb4",
    )
    op.create_index(
        "ix_vaccine_storage_requirements_vaccine_id",
        "vaccine_storage_requirements",
        ["vaccine_id"],
        unique=True,
    )

    op.create_table(
        "containers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("container_type", sa.String(length=32), nullable=False),
        sa.Column("capacity_liters", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "container_type IN ('ILR', 'DEEP_FREEZER', 'COLD_BOX', 'VACCINE_CARRIER')",
            name="ck_containers_type",
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'MAINTENANCE', 'OFFLINE', 'DECOMMISSIONED')",
            name="ck_containers_status",
        ),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("container_code"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_containers_phc_id", "containers", ["phc_id"], unique=False)
    op.create_index("ix_containers_container_code", "containers", ["container_code"], unique=True)

    op.create_table(
        "vaccine_batches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("vaccine_id", sa.String(length=36), nullable=False),
        sa.Column("batch_number", sa.String(length=80), nullable=False),
        sa.Column("manufacturing_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("doses_received", sa.Integer(), nullable=False),
        sa.Column("received_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["vaccine_id"], ["vaccine_master.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("vaccine_id", "batch_number", name="uq_vaccine_batch_number"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_vaccine_batches_vaccine_id", "vaccine_batches", ["vaccine_id"], unique=False)
    op.create_index("ix_vaccine_batches_batch_number", "vaccine_batches", ["batch_number"], unique=False)
    op.create_index("ix_vaccine_batches_expiry_date", "vaccine_batches", ["expiry_date"], unique=False)

    op.create_table(
        "container_vaccine_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phc_id", sa.String(length=36), nullable=False),
        sa.Column("container_id", sa.String(length=36), nullable=False),
        sa.Column("batch_id", sa.String(length=36), nullable=False),
        sa.Column("quantity_doses", sa.Integer(), nullable=False),
        sa.Column("approval_status", sa.String(length=24), nullable=False),
        sa.Column("submitted_by_id", sa.String(length=36), nullable=False),
        sa.Column("reviewed_by_id", sa.String(length=36), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "approval_status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_container_vaccine_records_status",
        ),
        sa.ForeignKeyConstraint(["batch_id"], ["vaccine_batches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["container_id"], ["containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phc_id"], ["phcs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["submitted_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_container_vaccine_records_phc_id", "container_vaccine_records", ["phc_id"], unique=False)
    op.create_index(
        "ix_container_vaccine_records_container_id", "container_vaccine_records", ["container_id"], unique=False
    )
    op.create_index("ix_container_vaccine_records_batch_id", "container_vaccine_records", ["batch_id"], unique=False)
    op.create_index(
        "ix_container_vaccine_records_approval_status",
        "container_vaccine_records",
        ["approval_status"],
        unique=False,
    )
    op.create_index(
        "ix_container_vaccine_records_submitted_by_id",
        "container_vaccine_records",
        ["submitted_by_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_container_vaccine_records_submitted_by_id", table_name="container_vaccine_records")
    op.drop_index("ix_container_vaccine_records_approval_status", table_name="container_vaccine_records")
    op.drop_index("ix_container_vaccine_records_batch_id", table_name="container_vaccine_records")
    op.drop_index("ix_container_vaccine_records_container_id", table_name="container_vaccine_records")
    op.drop_index("ix_container_vaccine_records_phc_id", table_name="container_vaccine_records")
    op.drop_table("container_vaccine_records")

    op.drop_index("ix_vaccine_batches_expiry_date", table_name="vaccine_batches")
    op.drop_index("ix_vaccine_batches_batch_number", table_name="vaccine_batches")
    op.drop_index("ix_vaccine_batches_vaccine_id", table_name="vaccine_batches")
    op.drop_table("vaccine_batches")

    op.drop_index("ix_containers_container_code", table_name="containers")
    op.drop_index("ix_containers_phc_id", table_name="containers")
    op.drop_table("containers")

    op.drop_index("ix_vaccine_storage_requirements_vaccine_id", table_name="vaccine_storage_requirements")
    op.drop_table("vaccine_storage_requirements")

    op.drop_index("ix_vaccine_master_category", table_name="vaccine_master")
    op.drop_index("ix_vaccine_master_code", table_name="vaccine_master")
    op.drop_table("vaccine_master")

    with op.batch_alter_table("phcs") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("contact_phone")
        batch_op.drop_column("address")
