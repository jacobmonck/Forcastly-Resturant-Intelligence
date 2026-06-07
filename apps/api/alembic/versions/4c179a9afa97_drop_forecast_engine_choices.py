"""drop_forecast_engine_choices

Revision ID: 4c179a9afa97
Revises: d7c2f3e85b91
Create Date: 2026-06-07 00:15:28.192965

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '4c179a9afa97'
down_revision: Union[str, Sequence[str], None] = 'd7c2f3e85b91'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(
        "ix_forecast_engine_choices_business_id",
        table_name="forecast_engine_choices",
        if_exists=True,
    )
    op.drop_constraint(
        "uq_engine_choice_biz_bucket",
        "forecast_engine_choices",
        type_="unique",
    )
    op.drop_table("forecast_engine_choices")


def downgrade() -> None:
    op.create_table(
        "forecast_engine_choices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("horizon_bucket", sa.String(length=20), nullable=False),
        sa.Column("chosen_engine", sa.String(length=50), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metrics_json", postgresql.JSONB(), nullable=True),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("business_id", "horizon_bucket", name="uq_engine_choice_biz_bucket"),
    )
    op.create_index(
        "ix_forecast_engine_choices_business_id",
        "forecast_engine_choices",
        ["business_id"],
    )
