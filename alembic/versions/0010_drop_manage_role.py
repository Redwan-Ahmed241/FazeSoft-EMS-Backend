"""Delete the manage_role permission. Step 2 of 2 (step 1 is 0009).

Run in the second deploy, once no running app instance checks manage_role.
Its role grants are deleted first, so this works whether or not the FK cascades.
Not exactly reversible: the downgrade below is approximate.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM public.role_permission
        WHERE perm_id IN (
            SELECT id FROM public.permission
            WHERE name = 'manage_role' OR trim(perm_desc) = 'manage_role'
        )
        """
    )
    op.execute(
        "DELETE FROM public.permission "
        "WHERE name = 'manage_role' OR trim(perm_desc) = 'manage_role'"
    )


def downgrade() -> None:
    # Approximate: recreates manage_role and grants it to every role holding
    # manage_roles (which, after 0009, includes every role that had manage_role).
    op.execute(
        """
        INSERT INTO public.permission (id, name, perm_desc, created_at)
        SELECT gen_random_uuid(), 'manage_role', 'manage_role', now()
        WHERE NOT EXISTS (
            SELECT 1 FROM public.permission
            WHERE name = 'manage_role' OR trim(perm_desc) = 'manage_role'
        )
        """
    )
    op.execute(
        """
        INSERT INTO public.role_permission (role_id, perm_id)
        SELECT DISTINCT rp.role_id, old_p.id
        FROM public.role_permission rp
        JOIN public.permission p
          ON p.id = rp.perm_id AND (p.name = 'manage_roles' OR trim(p.perm_desc) = 'manage_roles')
        CROSS JOIN LATERAL (
            SELECT id FROM public.permission WHERE name = 'manage_role' LIMIT 1
        ) old_p
        ON CONFLICT (role_id, perm_id) DO NOTHING
        """
    )
