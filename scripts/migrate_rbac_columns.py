"""
scripts/migrate_rbac_columns.py — Add id, assigned_by, created_at columns to role_permission and user_role.

Idempotent: safe to run against an existing database.

Run:
    python -m scripts.migrate_rbac_columns
"""
import asyncio
import os
import sys

from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def migrate_rbac_columns():
    print("Updating role_permission and user_role columns...")
    async with engine.begin() as conn:
        await conn.execute(text("""
            ALTER TABLE public.role_permission
            ADD COLUMN IF NOT EXISTS id uuid NOT NULL DEFAULT gen_random_uuid();
        """))
        await conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_role_permission_id
            ON public.role_permission (id);
        """))

        await conn.execute(text("""
            ALTER TABLE public.user_role
            ADD COLUMN IF NOT EXISTS id uuid NOT NULL DEFAULT gen_random_uuid(),
            ADD COLUMN IF NOT EXISTS assigned_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
            ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now();
        """))
        await conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_user_role_id
            ON public.user_role (id);
        """))

    print("RBAC columns migration complete.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(migrate_rbac_columns())
