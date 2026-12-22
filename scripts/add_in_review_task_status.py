"""
scripts/add_in_review_task_status.py — Add 'In Review' value to Postgres task_status enum.

Idempotent: safe to run against an existing database.

Run:
    python -m scripts.add_in_review_task_status
"""
import asyncio
import os
import sys

from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def add_in_review_status():
    print("Adding 'In Review' to task_status enum...")
    async with engine.connect() as conn:
        autocommit_conn = await conn.execution_options(isolation_level="AUTOCOMMIT")
        await autocommit_conn.execute(
            text("ALTER TYPE task_status ADD VALUE IF NOT EXISTS 'In Review';")
        )
    print("task_status enum updated.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(add_in_review_status())
