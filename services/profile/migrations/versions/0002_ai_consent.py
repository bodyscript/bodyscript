"""remember whether the user allowed AI plans

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("ai_consent_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("profiles", "ai_consent_at")
