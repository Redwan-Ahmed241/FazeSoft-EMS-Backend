"""
scripts/create_rate_limit_table.py — Creates public.rate_limit, the counter behind
app/core/rate_limit.py (login and signup limits).

Run BEFORE deploying: without the table, login and signup return 500.
Idempotent: safe to run more than once.

    python -m scripts.create_rate_limit_table
"""
import sys
import os
import asyncio
from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def main():
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.rate_limit (
                key          text PRIMARY KEY,
                window_start timestamptz NOT NULL DEFAULT now(),
                hits         integer NOT NULL DEFAULT 1
            );
        """))
        # Only the backend may touch it; the public (anon/authenticated) key must not.
        await conn.execute(text("ALTER TABLE public.rate_limit ENABLE ROW LEVEL SECURITY;"))
        await conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    REVOKE ALL ON public.rate_limit FROM anon;
                END IF;
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    REVOKE ALL ON public.rate_limit FROM authenticated;
                END IF;
            END $$;
        """))
    print("public.rate_limit is ready.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
