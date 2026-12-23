"""Baseline: the schema on main before Alembic was adopted.

Existing databases are marked with `alembic stamp 0001` and nothing runs.
This includes everything the legacy scripts/ created before this point.

Revision ID: 0001
Revises:
Create Date: 2026-12-22
"""
from typing import Sequence, Union

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
