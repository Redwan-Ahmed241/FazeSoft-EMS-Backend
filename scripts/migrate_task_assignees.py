"""
scripts/migrate_task_assignees.py — Create task_assignee table, backfill from task.assigned_to, and drop task.assigned_to.

Idempotent: safe to run against an existing database.

Run:
    python -m scripts.migrate_task_assignees
"""
import asyncio
import os
import sys

from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def migrate_task_assignees():
    print("Migrating task.assigned_to -> task_assignee...")
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.task_assignee (
                task_id uuid NOT NULL REFERENCES public.task(task_id) ON DELETE CASCADE,
                user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
                assigned_at timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (task_id, user_id)
            );
        """))

        await conn.execute(text("""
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

                    ALTER TABLE public.task DROP COLUMN assigned_to;
                END IF;
            END $$;
        """))

    print("task_assignee migration complete.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(migrate_task_assignees())
