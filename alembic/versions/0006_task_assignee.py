"""Create task_assignee, backfill it from task.assigned_to, and make that column nullable.

Step 1 of 2 for retiring task.assigned_to. The column is kept so app versions
that still read it keep working. It loses NOT NULL because the new app code
no longer writes it. 0011 drops it in a later, separate deploy.

The backfill is one INSERT ... SELECT. That is acceptable for task's size; a
large table would need a batched script instead.

Revision ID: 0006
Revises: 0004
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.task_assignee (
            task_id uuid NOT NULL REFERENCES public.task(task_id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
            assigned_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (task_id, user_id)
        )
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'task' AND column_name = 'assigned_to'
            ) THEN
                INSERT INTO public.task_assignee (task_id, user_id)
                SELECT task_id, assigned_to FROM public.task
                WHERE assigned_to IS NOT NULL
                ON CONFLICT DO NOTHING;

                ALTER TABLE public.task ALTER COLUMN assigned_to DROP NOT NULL;
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    # Lossy: a task with several assignees keeps only its earliest one.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'task' AND column_name = 'assigned_to'
            ) THEN
                UPDATE public.task t
                SET assigned_to = a.user_id
                FROM (
                    SELECT DISTINCT ON (task_id) task_id, user_id
                    FROM public.task_assignee
                    ORDER BY task_id, assigned_at
                ) a
                WHERE t.task_id = a.task_id AND t.assigned_to IS NULL;
            END IF;
        END $$;
        """
    )
    op.execute("DROP TABLE IF EXISTS public.task_assignee")
