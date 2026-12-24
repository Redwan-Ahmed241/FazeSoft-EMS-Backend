"""Index task.team_id and task_assignee.user_id.

Both back live query paths: tasks filtered by team_id, and the
/tasks/mine and /tasks/team lookups by assignee. They are built CONCURRENTLY
so writes to task aren't blocked, which requires an autocommit block.

If a CONCURRENTLY build fails it leaves an INVALID index, and IF NOT EXISTS
would then skip it. Drop it and re-run (see alembic/README.md).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_task_team_id ON public.task (team_id)"
        )
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_task_assignee_user_id "
            "ON public.task_assignee (user_id)"
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS public.ix_task_assignee_user_id")
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS public.ix_task_team_id")
