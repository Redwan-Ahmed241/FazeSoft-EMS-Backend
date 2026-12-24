"""Pin search_path on handle_new_user_role().

The function runs with its owner's rights (SECURITY DEFINER). Without a fixed search_path
it resolves table names through whatever schemas the caller has, so a look-alike table in
another schema could be picked up. Pinning it to public closes that. Behaviour is unchanged.

Downgrade does nothing (the unpinned version is the less safe one).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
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
        SET search_path = public, pg_temp
        """
    )


def downgrade() -> None:
    pass
