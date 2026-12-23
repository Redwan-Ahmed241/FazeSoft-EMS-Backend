"""Create the project_env table.

Downgrade drops the table and every project's env content with it.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.project_env (
            project_id uuid PRIMARY KEY REFERENCES public.project(project_id) ON DELETE CASCADE,
            content text NOT NULL DEFAULT '',
            updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.project_env")
