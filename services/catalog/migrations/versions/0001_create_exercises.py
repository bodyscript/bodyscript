"""create exercises and load the bundled catalog

Revision ID: 0001
Revises:
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from catalog_service.seed import bundled_exercises

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    table = op.create_table(
        "exercises",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False, unique=True),
        sa.Column("level", sa.String(20), nullable=False),
        sa.Column("equipment", sa.String(40), nullable=False),
        sa.Column("home_ok", sa.Boolean(), nullable=False),
        sa.Column("mechanic", sa.String(20)),
        sa.Column("muscles", JSON, nullable=False),
        sa.Column("images", JSON, nullable=False),
        sa.Column("instructions", JSON, nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_exercises_level", "exercises", ["level"])
    op.create_index("ix_exercises_equipment", "exercises", ["equipment"])
    op.create_index("ix_exercises_enabled", "exercises", ["enabled"])
    columns = ["id", "name", "level", "equipment", "home_ok", "mechanic", "muscles", "images", "instructions"]
    op.bulk_insert(table, [{k: ex[k] for k in columns} | {"enabled": True} for ex in bundled_exercises()])


def downgrade() -> None:
    op.drop_table("exercises")
