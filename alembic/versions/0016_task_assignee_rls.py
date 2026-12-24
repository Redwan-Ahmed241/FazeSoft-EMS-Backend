"""Enable row level security on public.task_assignee.

The other tables that hold access data (user_role, role_permission, task, project, notes,
rate_limit) already have RLS on production. With no policies, Supabase's public API (anon and
authenticated roles) can read nothing; the backend connects as the table owner and is not affected.

Downgrade does nothing: switching RLS off would expose the table.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-24
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE IF EXISTS public.task_assignee ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    pass
