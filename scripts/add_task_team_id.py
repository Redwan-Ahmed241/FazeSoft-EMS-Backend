"""
scripts/add_task_team_id.py — Add optional team_id column to public.task.

Idempotent: safe to run against an existing database.

Run:
    python -m scripts.add_task_team_id
"""
import asyncio
import os
import sys

from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def add_task_team_id():
    print("Adding team_id column to public.task...")
    async with engine.begin() as conn:
        await conn.execute(text("""
            ALTER TABLE public.task
            ADD COLUMN IF NOT EXISTS team_id uuid REFERENCES public.teams(team_id) ON DELETE SET NULL;
        """))
    print("public.task.team_id is ready.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(add_task_team_id())
