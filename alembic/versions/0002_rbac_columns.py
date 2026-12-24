"""Add id, assigned_by, created_at to role_permission and user_role.

Both tables are small (roles x permissions, one row per user), so the
table rewrite caused by the volatile gen_random_uuid() default is brief.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE public.role_permission "
        "ADD COLUMN IF NOT EXISTS id uuid NOT NULL DEFAULT gen_random_uuid()"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_role_permission_id ON public.role_permission (id)"
    )
    op.execute(
        "ALTER TABLE public.user_role "
        "ADD COLUMN IF NOT EXISTS id uuid NOT NULL DEFAULT gen_random_uuid(), "
        "ADD COLUMN IF NOT EXISTS assigned_by uuid REFERENCES auth.users(id) ON DELETE SET NULL, "
        "ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now()"
    )
    # A table built from the models already has the column but no default; make sure it has one.
    op.execute("ALTER TABLE public.role_permission ALTER COLUMN id SET DEFAULT gen_random_uuid()")
    op.execute("ALTER TABLE public.user_role ALTER COLUMN id SET DEFAULT gen_random_uuid()")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_user_role_id ON public.user_role (id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.uq_user_role_id")
    op.execute(
        "ALTER TABLE public.user_role "
        "DROP COLUMN IF EXISTS created_at, "
        "DROP COLUMN IF EXISTS assigned_by, "
        "DROP COLUMN IF EXISTS id"
    )
    op.execute("DROP INDEX IF EXISTS public.uq_role_permission_id")
    op.execute("ALTER TABLE public.role_permission DROP COLUMN IF EXISTS id")
