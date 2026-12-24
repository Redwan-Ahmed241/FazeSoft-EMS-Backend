"""Add permission.name, the permission code the app checks against.

The model gained this column in 36f7cf4 but no migration ever added it, so
databases created before that commit are missing it and every permission
check fails against them. Supabase already has it; there this is a no-op.

Existing values are never overwritten: the backfill only fills NULLs, and
takes the value from perm_desc, which is what older rows store the code in.
The table holds one row per permission, so the brief lock is not a concern.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE public.permission ADD COLUMN IF NOT EXISTS name text")
    op.execute(
        "UPDATE public.permission SET name = trim(perm_desc) "
        "WHERE name IS NULL AND nullif(trim(perm_desc), '') IS NOT NULL"
    )
    # Stop rather than invent a code for a permission that has neither value.
    op.execute(
        """
        DO $$
        DECLARE
            unnamed bigint;
        BEGIN
            SELECT count(*) INTO unnamed
            FROM public.permission
            WHERE nullif(trim(coalesce(name, '')), '') IS NULL;

            IF unnamed > 0 THEN
                RAISE EXCEPTION
                    'Cannot set permission.name NOT NULL: % row(s) have no name and no perm_desc to derive one from', unnamed;
            END IF;
        END $$;
        """
    )
    op.execute("ALTER TABLE public.permission ALTER COLUMN name SET NOT NULL")


def downgrade() -> None:
# Not reversed: this object existed on production before Alembic, so undoing it would damage that database.
    pass
