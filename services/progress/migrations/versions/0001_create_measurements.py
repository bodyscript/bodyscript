"""create measurements

Revision ID: 0001
Revises:
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "measurements",
        sa.Column("scan_id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("goal", sa.String(20), nullable=False),
        sa.Column("weight_kg", sa.Float(), nullable=False),
        sa.Column("bfm_kg", sa.Float(), nullable=False),
        sa.Column("smm_kg", sa.Float(), nullable=False),
        sa.Column("pbf_percent", sa.Float(), nullable=False),
        sa.Column("ffm_kg", sa.Float(), nullable=False),
        sa.Column("bmr_kcal", sa.Integer(), nullable=False),
        sa.Column("calories_kcal", sa.Integer()),
        sa.Column("adjustment_percent", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_measurements_user_id", "measurements", ["user_id"])
    op.create_index("ix_measurements_measured_at", "measurements", ["measured_at"])


def downgrade() -> None:
    op.drop_table("measurements")
