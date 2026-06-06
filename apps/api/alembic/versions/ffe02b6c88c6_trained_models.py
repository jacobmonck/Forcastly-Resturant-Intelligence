"""trained_models

Revision ID: ffe02b6c88c6
Revises: a74fa60a1b94
Create Date: 2026-06-04 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from app.shared import db_types

# revision identifiers, used by Alembic.
revision: str = "ffe02b6c88c6"
down_revision: Union[str, Sequence[str], None] = "a74fa60a1b94"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add trained_models registry table."""
    op.create_table(
        "trained_models",
        sa.Column("id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("business_id", db_types.FlexibleUUID(), nullable=False),
        sa.Column("model_kind", sa.String(length=50), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("storage_uri", sa.String(length=500), nullable=False),
        sa.Column("training_start_date", sa.Date(), nullable=True),
        sa.Column("training_end_date", sa.Date(), nullable=True),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("baseline_wape", sa.Float(), nullable=True),
        sa.Column("metrics_json", db_types.FlexibleJSON(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default="true",
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_trained_models_business_id"),
        "trained_models",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_trained_models_is_active"),
        "trained_models",
        ["is_active"],
        unique=False,
    )
    op.create_index(
        op.f("ix_trained_models_model_kind"),
        "trained_models",
        ["model_kind"],
        unique=False,
    )


def downgrade() -> None:
    """Drop trained_models registry table."""
    op.drop_index(op.f("ix_trained_models_model_kind"), table_name="trained_models")
    op.drop_index(op.f("ix_trained_models_is_active"), table_name="trained_models")
    op.drop_index(op.f("ix_trained_models_business_id"), table_name="trained_models")
    op.drop_table("trained_models")
