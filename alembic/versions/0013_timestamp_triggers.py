"""Timestamp triggers that exist on production but were never in the repo.

- client.updated_at       is set on every UPDATE (trigger_client_updated_at)
- task_submission.submitted_at is set on every UPDATE (trigger_submission_submitted_at)

Definitions copied from production. Idempotent: functions use CREATE OR REPLACE,
triggers are dropped and recreated. Note submitted_at is refreshed on ANY update of a
submission row, as it is on production today.

Downgrade drops both triggers and both functions.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.update_updated_at_column()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $function$
        BEGIN
            NEW.updated_at = CURRENT_TIMESTAMP;
            RETURN NEW;
        END;
        $function$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.update_submitted_at_column()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $function$
        BEGIN
            NEW.submitted_at = CURRENT_TIMESTAMP;
            RETURN NEW;
        END;
        $function$
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trigger_client_updated_at ON public.client")
    op.execute(
        """
        CREATE TRIGGER trigger_client_updated_at
            BEFORE UPDATE ON public.client
            FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column()
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trigger_submission_submitted_at ON public.task_submission")
    op.execute(
        """
        CREATE TRIGGER trigger_submission_submitted_at
            BEFORE UPDATE ON public.task_submission
            FOR EACH ROW EXECUTE FUNCTION public.update_submitted_at_column()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trigger_submission_submitted_at ON public.task_submission")
    op.execute("DROP TRIGGER IF EXISTS trigger_client_updated_at ON public.client")
    op.execute("DROP FUNCTION IF EXISTS public.update_submitted_at_column()")
    op.execute("DROP FUNCTION IF EXISTS public.update_updated_at_column()")
