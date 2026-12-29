"""
scripts/update_db_schema.py — Migration script for updating tables and RLS policies.

Run:
    python -m scripts.update_db_schema
"""
import sys
import os
import asyncio
from sqlalchemy import text

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def update_schema():
    print("Connecting to database and updating schema...")
    async with engine.begin() as conn:
        print("Updating profiles table columns...")
        await conn.execute(text("""
            ALTER TABLE public.profiles 
            ADD COLUMN IF NOT EXISTS phone text,
            ADD COLUMN IF NOT EXISTS location text,
            ADD COLUMN IF NOT EXISTS job_title text,
            ADD COLUMN IF NOT EXISTS bio text,
            ADD COLUMN IF NOT EXISTS avatar text;
        """))

        print("Updating users table columns...")
        await conn.execute(text("""
            ALTER TABLE public.users 
            ADD COLUMN IF NOT EXISTS role text NOT NULL DEFAULT 'Candidate',
            ADD COLUMN IF NOT EXISTS phone text,
            ADD COLUMN IF NOT EXISTS location text,
            ADD COLUMN IF NOT EXISTS job_title text,
            ADD COLUMN IF NOT EXISTS bio text,
            ADD COLUMN IF NOT EXISTS avatar text;
        """))

        print("Updating candidates table columns...")
        await conn.execute(text("""
            ALTER TABLE public.candidates 
            ADD COLUMN IF NOT EXISTS education jsonb DEFAULT '[]',
            ADD COLUMN IF NOT EXISTS certifications jsonb DEFAULT '[]';
        """))

        print("Creating interviews table...")
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.interviews (
                id SERIAL PRIMARY KEY,
                candidate_name text NOT NULL,
                candidate_email text NOT NULL,
                position text NOT NULL,
                date text NOT NULL,
                time text NOT NULL,
                duration text NOT NULL,
                type text NOT NULL,
                interviewer text NOT NULL,
                meeting_link text,
                avatar text,
                created_at timestamptz DEFAULT now()
            );
        """))

        print("Creating notifications table...")
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.notifications (
                id SERIAL PRIMARY KEY,
                user_id uuid NOT NULL,
                title text NOT NULL,
                message text NOT NULL,
                type text NOT NULL DEFAULT 'info',
                is_read boolean NOT NULL DEFAULT false,
                created_at timestamptz DEFAULT now()
            );
        """))

        print("Creating password_reset_otps table...")
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.password_reset_otps (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
                email varchar(255) NOT NULL,
                purpose varchar(50) NOT NULL DEFAULT 'password_reset',
                otp_hash varchar(255) NOT NULL,
                attempts integer NOT NULL DEFAULT 0,
                is_used boolean NOT NULL DEFAULT false,
                expires_at timestamptz NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now()
            );
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_password_reset_otps_user_id
            ON public.password_reset_otps (user_id);
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_password_reset_otps_email_purpose
            ON public.password_reset_otps (email, purpose);
        """))

        # Supabase exposes every public table to the anon key. This table holds
        # OTP hashes, so close it: the backend role bypasses RLS.
        await conn.execute(text("ALTER TABLE public.password_reset_otps ENABLE ROW LEVEL SECURITY;"))
        await conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    REVOKE ALL ON public.password_reset_otps FROM anon;
                END IF;
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    REVOKE ALL ON public.password_reset_otps FROM authenticated;
                END IF;
            END $$;
        """))

        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.rate_limit (
                key text PRIMARY KEY,
                window_start timestamptz NOT NULL DEFAULT now(),
                hits integer NOT NULL DEFAULT 1
            );
        """))

        # Supabase exposes every public table to the anon key. This table holds
        # OTP hashes, so close it: the backend role bypasses RLS.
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

        print("Enabling RLS on interviews...")
        await conn.execute(text("ALTER TABLE public.interviews ENABLE ROW LEVEL SECURITY;"))

        await conn.execute(text("DROP POLICY IF EXISTS \"HR full access\" ON public.interviews;"))
        await conn.execute(text("DROP POLICY IF EXISTS \"Candidate reads own\" ON public.interviews;"))

        print("Creating policies on interviews...")
        await conn.execute(text("""
            CREATE POLICY "HR full access" ON public.interviews FOR ALL
            USING (public.get_my_role() IN ('HR', 'HR_Manager', 'CTO', 'Head_of_Operations'));
        """))
        await conn.execute(text("""
            CREATE POLICY "Candidate reads own" ON public.interviews FOR SELECT
            USING (
                candidate_email = (SELECT email FROM public.profiles WHERE id = auth.uid())
            );
        """))

        print("Enabling RLS on notifications...")
        await conn.execute(text("ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;"))

        await conn.execute(text("DROP POLICY IF EXISTS \"Users read own\" ON public.notifications;"))
        await conn.execute(text("DROP POLICY IF EXISTS \"Users update own\" ON public.notifications;"))
        await conn.execute(text("DROP POLICY IF EXISTS \"HR write notifications\" ON public.notifications;"))

        print("Creating policies on notifications...")
        await conn.execute(text("""
            CREATE POLICY "Users read own" ON public.notifications FOR SELECT
            USING (user_id = auth.uid());
        """))
        await conn.execute(text("""
            CREATE POLICY "Users update own" ON public.notifications FOR UPDATE
            USING (user_id = auth.uid());
        """))
        await conn.execute(text("""
            CREATE POLICY "HR write notifications" ON public.notifications FOR INSERT
            WITH CHECK (true);
        """))

        print("Schema update completed successfully! ✅")


if __name__ == "__main__":
    asyncio.run(update_schema())
