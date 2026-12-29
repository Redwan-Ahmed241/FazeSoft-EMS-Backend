"""Editing must not silently overwrite a change someone else made meanwhile."""
import asyncio
import os
import unittest
from datetime import date
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException

os.environ.setdefault("SECRET_KEY", "test-only-" + "x" * 40)

from app.api.v1.routers import task_router  # noqa: E402
from app.schemas.portal import JobUpdate  # noqa: E402
from app.schemas.task import TaskUpdate  # noqa: E402
from app.services import portal_service  # noqa: E402
from app.services.concurrency import ensure_unchanged  # noqa: E402


def row(**values):
    return SimpleNamespace(**values)


class EnsureUnchanged(unittest.TestCase):
    def test_refuses_and_names_the_field_someone_else_changed(self):
        with self.assertRaises(HTTPException) as caught:
            ensure_unchanged(row(title="theirs"), {"title": "mine"}, {"title": "original"})
        self.assertEqual(caught.exception.status_code, 409)
        self.assertIn("title", caught.exception.detail)

    def test_allows_an_edit_of_the_current_value(self):
        ensure_unchanged(row(title="original"), {"title": "mine"}, {"title": "original"})

    def test_a_change_to_a_different_field_is_not_a_conflict(self):
        ensure_unchanged(row(title="original", status="Done"), {"title": "mine"}, {"title": "original"})

    def test_both_making_the_same_change_is_not_a_conflict(self):
        ensure_unchanged(row(title="same"), {"title": "same"}, {"title": "original"})

    def test_compares_dates_as_the_client_received_them(self):
        ensure_unchanged(row(end=date(2026, 1, 1)), {"end": date(2026, 2, 1)}, {"end": "2026-01-01"})
        with self.assertRaises(HTTPException):
            ensure_unchanged(row(end=date(2026, 3, 1)), {"end": date(2026, 2, 1)}, {"end": "2026-01-01"})

    def test_an_empty_column_is_not_someone_elses_change(self):
        # Screens show a default where the database holds nothing.
        ensure_unchanged(row(salary=None), {"salary": "50k"}, {"salary": "Competitive"})

    def test_clients_that_send_no_expectation_still_save(self):
        ensure_unchanged(row(title="theirs"), {"title": "mine"}, None)


class JobEdit(unittest.TestCase):
    def test_stale_job_edit_is_refused_and_nothing_is_written(self):
        job = row(title="theirs")
        db = SimpleNamespace(commit=mock.AsyncMock(), refresh=mock.AsyncMock())
        with mock.patch.object(portal_service, "_get_or_404", mock.AsyncMock(return_value=job)) as get:
            with self.assertRaises(HTTPException):
                asyncio.run(portal_service.PortalService.update_job(
                    db, 1, JobUpdate(title="mine", expected={"title": "original"})))
        self.assertEqual(job.title, "theirs")
        db.commit.assert_not_called()
        self.assertTrue(get.call_args.kwargs.get("lock"))


class AssigneeStatusMove(unittest.TestCase):
    """An assignee may change only the status; saying what it was before is not a change."""

    def move(self, payload):
        me = SimpleNamespace(id=1, role_names=set())
        found = [None, row(assigned_to=1)]  # no update_task permission, then their task
        db = SimpleNamespace(execute=mock.AsyncMock(
            side_effect=[SimpleNamespace(scalar_one_or_none=lambda v=v: v) for v in found]))
        with mock.patch.object(task_router, "is_staff", return_value=False), \
             mock.patch.object(task_router.TaskService, "update_task", mock.AsyncMock(return_value="saved")):
            return asyncio.run(task_router.update_task("p", "t", payload, None, me, db))

    def test_status_with_its_expected_value_is_allowed(self):
        self.assertEqual(self.move(TaskUpdate(status="Done", expected={"status": "Todo"})), "saved")

    def test_other_fields_are_still_refused(self):
        with self.assertRaises(HTTPException) as caught:
            self.move(TaskUpdate(title="x", expected={"title": "y"}))
        self.assertEqual(caught.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
