"""Add the project_delete permission and give it to the CTO.

PUT and DELETE /projects/{id} now require project_delete. Additive only. Other roles can be
given it later through the role endpoints.

Downgrade does nothing: removing it could lock the CTO out of project edits.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-24
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO public.permission (id, name, perm_desc, created_at)
        SELECT gen_random_uuid(), 'project_delete', 'project_delete', now()
        WHERE NOT EXISTS (
            SELECT 1 FROM public.permission p
            WHERE p.name = 'project_delete' OR trim(p.perm_desc) = 'project_delete'
        )
        """
    )
    op.execute(
        """
        INSERT INTO public.role_permission (role_id, perm_id)
        SELECT r.id, p.id
        FROM public.role r
        CROSS JOIN public.permission p
        WHERE lower(r.name) = 'cto' AND p.name = 'project_delete'
        ON CONFLICT (role_id, perm_id) DO NOTHING
        """
    )


def downgrade() -> None:
    pass
