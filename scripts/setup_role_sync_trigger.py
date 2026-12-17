"""
scripts/setup_role_sync_trigger.py — Create Postgres trigger that mirrors public.user_role
into auth.users.raw_app_meta_data->>'role', so the two never drift apart.

Fires on every INSERT/UPDATE/DELETE of public.user_role (which covers the
on_auth_user_created signup trigger, AuthService.create_employee, and
AuthService.change_user_role — every current and future write path into that table).
"""
import sys
import os
import asyncio
from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.core.database import engine

SQL_FUNC = """
CREATE OR REPLACE FUNCTION public.sync_user_role_to_app_meta_data()
RETURNS TRIGGER AS $$
DECLARE
    v_user_id uuid;
    v_role_name text;
BEGIN
    v_user_id := COALESCE(NEW.user_id, OLD.user_id);

    SELECT lower(COALESCE(r.name, r.role_desc))
    INTO v_role_name
    FROM public.user_role ur
    JOIN public.role r ON r.id = ur.role_id
    WHERE ur.user_id = v_user_id
    ORDER BY ur.role_id
    LIMIT 1;

    UPDATE auth.users
    SET raw_app_meta_data = COALESCE(raw_app_meta_data, '{}'::jsonb)
        || jsonb_build_object('role', COALESCE(v_role_name, 'candidate'))
    WHERE id = v_user_id;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp;
"""

SQL_DROP = "DROP TRIGGER IF EXISTS on_user_role_changed ON public.user_role;"

SQL_TRIGGER = """
CREATE TRIGGER on_user_role_changed
    AFTER INSERT OR UPDATE OR DELETE ON public.user_role
    FOR EACH ROW
    EXECUTE FUNCTION public.sync_user_role_to_app_meta_data();
"""


async def apply():
    print("Setting up user_role -> raw_app_meta_data sync trigger...")
    async with engine.begin() as conn:
        await conn.execute(text(SQL_FUNC))
        await conn.execute(text(SQL_DROP))
        await conn.execute(text(SQL_TRIGGER))
    print("Trigger created successfully!")


if __name__ == "__main__":
    asyncio.run(apply())
