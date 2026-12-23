"""Drop task.assigned_to. Step 2 of 2 (step 1 is 0006).

Run this in a separate deploy, only once every running app instance uses
task_assignee. It first re-runs the backfill to pick up rows that older app
instances wrote after 0006, then refuses to drop the column if any assignment
is still missing from task_assignee.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
            missing bigint;
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'task' AND column_name = 'assigned_to'
            ) THEN
                INSERT INTO public.task_assignee (task_id, user_id)
                SELECT task_id, assigned_to FROM public.task
                WHERE assigned_to IS NOT NULL
                ON CONFLICT DO NOTHING;

                SELECT count(*) INTO missing
                FROM public.task t
                WHERE t.assigned_to IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM public.task_assignee a
                      WHERE a.task_id = t.task_id AND a.user_id = t.assigned_to
                  );

                IF missing > 0 THEN
                    RAISE EXCEPTION
                        'Refusing to drop task.assigned_to: % assignment(s) missing from task_assignee', missing;
                END IF;

                ALTER TABLE public.task DROP COLUMN assigned_to;
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    # Lossy: a task with several assignees gets back only its earliest one.
    op.execute(
        "ALTER TABLE public.task "
        "ADD COLUMN IF NOT EXISTS assigned_to uuid REFERENCES auth.users(id) ON DELETE CASCADE"
    )
    op.execute(
        """
        UPDATE public.task t
        SET assigned_to = a.user_id
        FROM (
            SELECT DISTINCT ON (task_id) task_id, user_id
            FROM public.task_assignee
            ORDER BY task_id, assigned_at
        ) a
        WHERE t.task_id = a.task_id AND t.assigned_to IS NULL
        """
    )
