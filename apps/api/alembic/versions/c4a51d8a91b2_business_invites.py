"""business_invites

Revision ID: c4a51d8a91b2
Revises: ffe02b6c88c6
Create Date: 2026-06-05 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.shared import db_types

# revision identifiers, used by Alembic.
revision: str = "c4a51d8a91b2"
down_revision: Union[str, Sequence[str], None] = "ffe02b6c88c6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add `business_invites` table for invite-code based team joining."""
    op.create_table(
        "business_invites",
        sa.Column("id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("business_id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="member"),
        sa.Column("created_by_user_id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("max_uses", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("uses_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "is_revoked", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code_hash", name="uq_business_invites_code_hash"),
    )
    op.create_index(
        "ix_business_invites_business_id",
        "business_invites",
        ["business_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_business_invites_business_id", table_name="business_invites")
    op.drop_table("business_invites")
