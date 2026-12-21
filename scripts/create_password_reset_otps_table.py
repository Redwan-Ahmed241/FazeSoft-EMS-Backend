"""
scripts/create_password_reset_otps_table.py — Creates the password_reset_otps table
for email OTP verification (password reset and OAuth/passwordless account deletion).

Idempotent: safe to run against an existing database.

Run:
    python -m scripts.create_password_reset_otps_table
"""
import sys
import os
import asyncio
from sqlalchemy import text

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import engine


async def create_password_reset_otps_table():
    print("Connecting to database and creating password_reset_otps table...")
    async with engine.begin() as conn:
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

    print("password_reset_otps table is ready.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_password_reset_otps_table())
