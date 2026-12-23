"""Bring the old one-off scripts under Alembic: rate_limit, notes, and two triggers.

Replaces scripts/create_rate_limit_table.py, create_notes_table.py,
add_subsections_to_notes.py, setup_candidate_trigger.py and setup_role_sync_trigger.py.

Everything is idempotent (IF NOT EXISTS / CREATE OR REPLACE / drop-and-recreate the
trigger), so it is harmless on databases that already have these objects.
Needs the role and user_role tables (created by scripts/migrate.py) and Supabase's
auth.users.

Downgrade drops the rate_limit and notes tables (notes content is lost) and both
triggers. It does not recreate anything.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- rate_limit (login / signup / resume counters) ---
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.rate_limit (
            key          text PRIMARY KEY,
            window_start timestamptz NOT NULL DEFAULT now(),
            hits         integer NOT NULL DEFAULT 1
        )
        """
    )
    op.execute("ALTER TABLE public.rate_limit ENABLE ROW LEVEL SECURITY")
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON public.rate_limit FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON public.rate_limit FROM authenticated;
            END IF;
        END $$
        """
    )

    # --- notes (Notepad) ---
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.notes (
            note_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
            parent_id uuid REFERENCES public.notes(note_id) ON DELETE CASCADE,
            order_index integer NOT NULL DEFAULT 0,
            title varchar(255) NOT NULL,
            content text NOT NULL DEFAULT '',
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # Older databases created notes before subsections existed.
    op.execute(
        "ALTER TABLE public.notes ADD COLUMN IF NOT EXISTS "
        "parent_id uuid REFERENCES public.notes(note_id) ON DELETE CASCADE"
    )
    op.execute("ALTER TABLE public.notes ADD COLUMN IF NOT EXISTS order_index integer NOT NULL DEFAULT 0")
    op.execute("CREATE INDEX IF NOT EXISTS ix_notes_user_id ON public.notes (user_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_notes_parent_id ON public.notes (parent_id)")

    # --- trigger: every new auth user gets the Candidate role ---
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.handle_new_user_role()
        RETURNS TRIGGER AS $$
        DECLARE
            v_role_id uuid;
        BEGIN
            SELECT id INTO v_role_id
            FROM public.role
            WHERE role_desc ILIKE 'Candidate' OR name ILIKE 'Candidate'
            LIMIT 1;

            IF v_role_id IS NOT NULL THEN
                INSERT INTO public.user_role (user_id, role_id)
                VALUES (NEW.id, v_role_id)
                ON CONFLICT (user_id, role_id) DO NOTHING;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER
        """
    )
    op.execute("DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users")
    op.execute(
        """
        CREATE TRIGGER on_auth_user_created
            AFTER INSERT ON auth.users
            FOR EACH ROW
            EXECUTE FUNCTION public.handle_new_user_role()
        """
    )

    # --- trigger: mirror user_role into auth.users.raw_app_meta_data->>'role' ---
    op.execute(
        """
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
        SET search_path = public, pg_temp
        """
    )
    op.execute("DROP TRIGGER IF EXISTS on_user_role_changed ON public.user_role")
    op.execute(
        """
        CREATE TRIGGER on_user_role_changed
            AFTER INSERT OR UPDATE OR DELETE ON public.user_role
            FOR EACH ROW
            EXECUTE FUNCTION public.sync_user_role_to_app_meta_data()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS on_user_role_changed ON public.user_role")
    op.execute("DROP FUNCTION IF EXISTS public.sync_user_role_to_app_meta_data()")
    op.execute("DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users")
    op.execute("DROP FUNCTION IF EXISTS public.handle_new_user_role()")
    op.execute("DROP TABLE IF EXISTS public.notes")
    op.execute("DROP TABLE IF EXISTS public.rate_limit")
