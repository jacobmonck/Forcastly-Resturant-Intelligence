"""memberships unique on (business_id, user_id)

Revision ID: d7c2f3e85b91
Revises: c4a51d8a91b2
Create Date: 2026-06-05 14:00:00.000000

Belt-and-suspenders for an app-level invariant: at most one ``memberships``
row per ``(business_id, user_id)``. Both code paths that add memberships
(``add_by_email`` and invite ``redeem``) already check-then-insert, but two
concurrent requests can both pass the check before either commits. The DB
constraint turns that race into a clean IntegrityError instead of letting
two active rows coexist.

The migration deduplicates any pre-existing offenders before adding the
constraint. Keeps the row with the newer ``created_at`` (assumed to be the
intent of the most recent action — re-add or re-grant). For ``ON CONFLICT``
to behave sensibly on Postgres, the constraint name is stable.
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d7c2f3e85b91"
down_revision: Union[str, Sequence[str], None] = "c4a51d8a91b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop any duplicate rows first — without this the ADD CONSTRAINT
    # would fail on a populated DB. Keep the most recently created row
    # per (business_id, user_id).
    op.execute(
        """
        DELETE FROM memberships m1
        USING memberships m2
        WHERE m1.business_id = m2.business_id
          AND m1.user_id     = m2.user_id
          AND m1.created_at < m2.created_at
        """
    )
    op.create_unique_constraint(
        "uq_memberships_business_user",
        "memberships",
        ["business_id", "user_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_memberships_business_user",
        "memberships",
        type_="unique",
    )
