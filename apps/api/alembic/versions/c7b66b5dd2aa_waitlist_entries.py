"""waitlist_entries

Revision ID: c7b66b5dd2aa
Revises: d7c2f3e85b91
Create Date: 2026-06-06 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.shared import db_types

# revision identifiers, used by Alembic.
revision: str = "c7b66b5dd2aa"
down_revision: Union[str, Sequence[str], None] = "d7c2f3e85b91"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the public waitlist email-capture table."""
    op.create_table(
        "waitlist_entries",
        sa.Column("id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=True),
        sa.Column("referrer", sa.String(length=1024), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_waitlist_entries_email"),
    )
    op.create_index(
        "ix_waitlist_entries_ip_hash",
        "waitlist_entries",
        ["ip_hash"],
    )


def downgrade() -> None:
    op.drop_index("ix_waitlist_entries_ip_hash", table_name="waitlist_entries")
    op.drop_table("waitlist_entries")
