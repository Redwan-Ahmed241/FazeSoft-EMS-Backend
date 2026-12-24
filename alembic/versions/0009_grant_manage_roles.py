"""Make sure manage_roles and view_roles exist and the CTO holds them. Additive only.

The new app code checks manage_roles (create employees, change roles) and view_roles.
Any role that held the old manage_role also gets manage_roles. Without this the CTO
could not manage roles until someone ran scripts.seed_roles by hand.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_OLD = "(p.name = 'manage_role' OR trim(p.perm_desc) = 'manage_role')"
_NEW = "(p.name = 'manage_roles' OR trim(p.perm_desc) = 'manage_roles')"


def upgrade() -> None:
    # Make sure manage_roles exists (it does on seeded databases).
    op.execute(
        f"""
        INSERT INTO public.permission (id, name, perm_desc, created_at)
        SELECT gen_random_uuid(), 'manage_roles', 'manage_roles', now()
        WHERE EXISTS (SELECT 1 FROM public.permission p WHERE {_OLD})
          AND NOT EXISTS (SELECT 1 FROM public.permission p WHERE {_NEW})
        """
    )
    op.execute(
        f"""
        INSERT INTO public.role_permission (role_id, perm_id)
        SELECT DISTINCT rp.role_id, new_p.id
        FROM public.role_permission rp
        JOIN public.permission p ON p.id = rp.perm_id AND {_OLD}
        CROSS JOIN LATERAL (
            SELECT p.id FROM public.permission p WHERE {_NEW} ORDER BY p.created_at LIMIT 1
        ) new_p
        ON CONFLICT (role_id, perm_id) DO NOTHING
        """
    )


    op.execute(
        """
        INSERT INTO public.permission (id, name, perm_desc, created_at)
        SELECT gen_random_uuid(), v.n, v.n, now()
        FROM (VALUES ('manage_roles'), ('view_roles')) AS v(n)
        WHERE NOT EXISTS (
            SELECT 1 FROM public.permission p WHERE p.name = v.n OR trim(p.perm_desc) = v.n
        )
        """
    )
    op.execute(
        """
        INSERT INTO public.role_permission (role_id, perm_id)
        SELECT r.id, p.id
        FROM public.role r
        CROSS JOIN public.permission p
        WHERE lower(r.name) = 'cto' AND p.name IN ('manage_roles', 'view_roles')
        ON CONFLICT (role_id, perm_id) DO NOTHING
        """
    )


def downgrade() -> None:
    # Not reversed: we can't tell which roles held manage_roles before this ran,
    # and removing it could lock admins out of role management.
    pass
