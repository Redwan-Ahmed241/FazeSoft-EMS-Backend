"""
scripts/create_project_env_table.py — Creates the project_env table.

Idempotent: safe to run against an existing database.

Run:
    python -m scripts.create_project_env_table
"""
import asyncio
import os
import sys

from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def create_project_env_table():
    print("Creating project_env table...")
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.project_env (
                project_id uuid PRIMARY KEY REFERENCES public.project(project_id) ON DELETE CASCADE,
                content text NOT NULL DEFAULT '',
                updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            );
        """))

    print("project_env table is ready.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_project_env_table())
