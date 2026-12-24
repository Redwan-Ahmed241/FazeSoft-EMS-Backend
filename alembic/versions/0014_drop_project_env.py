"""Drop public.project_env (the project env feature was removed).

The project env feature was removed. Production never had the table, so this is a no-op
there. A database that created it earlier loses the table and every project's env content.

Downgrade does nothing: the table and its content are not recreated.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.project_env")


def downgrade() -> None:
    pass
