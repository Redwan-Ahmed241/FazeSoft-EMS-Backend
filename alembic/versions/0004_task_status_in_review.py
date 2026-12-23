"""Add 'In Review' to the task_status enum.

Postgres cannot add an enum value inside a transaction, so this runs in an
autocommit block. Postgres also cannot remove an enum value, so downgrade
is a no-op: this step is irreversible.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE task_status ADD VALUE IF NOT EXISTS 'In Review'")


def downgrade() -> None:
    pass
