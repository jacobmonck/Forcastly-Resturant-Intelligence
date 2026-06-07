"""add_bundle_schema_version

Revision ID: ff1d9f932f11
Revises: 09e1d1a3fafe
Create Date: 2026-06-07 00:15:54.044423

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ff1d9f932f11'
down_revision: Union[str, Sequence[str], None] = '09e1d1a3fafe'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "trained_models",
        sa.Column(
            "bundle_schema_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )


def downgrade() -> None:
    op.drop_column("trained_models", "bundle_schema_version")
