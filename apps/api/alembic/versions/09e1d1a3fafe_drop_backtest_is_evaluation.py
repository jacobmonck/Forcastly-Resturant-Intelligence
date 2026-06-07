"""drop_backtest_is_evaluation

Revision ID: 09e1d1a3fafe
Revises: 4c179a9afa97
Create Date: 2026-06-07 00:15:43.969001

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '09e1d1a3fafe'
down_revision: Union[str, Sequence[str], None] = '4c179a9afa97'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("backtest_jobs", "is_evaluation")


def downgrade() -> None:
    op.add_column(
        "backtest_jobs",
        sa.Column(
            "is_evaluation",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
