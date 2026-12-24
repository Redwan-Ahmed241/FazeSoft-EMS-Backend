"""Add optional task.team_id. Its index is created CONCURRENTLY in 0007.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE public.task "
        "ADD COLUMN IF NOT EXISTS team_id uuid REFERENCES public.teams(team_id) ON DELETE SET NULL"
    )


def downgrade() -> None:
# Not reversed: this object existed on production before Alembic, so undoing it would damage that database.
    pass
