"""
Access-control and regression tests. No database needed.

Run from backend/:  python -m unittest discover -s tests -v
"""
import asyncio
import json
import unittest
import uuid
from datetime import date
from unittest.mock import AsyncMock, MagicMock

from fastapi import HTTPException

from app.core.auth import get_current_user
from app.core.database import get_db
from app.main import app


class Reply:
    def __init__(self, status_code, body):
        self.status_code, self.text = status_code, body.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.text)


class Client:
    """Minimal in-process ASGI client (starlette's TestClient needs httpx)."""

    def _call(self, method, path, json_body=None, files=None):
        headers, body = [], b""
        if json_body is not None:
            headers, body = [(b"content-type", b"application/json")], json.dumps(json_body).encode()
        if files:
            field, (name, data) = next(iter(files.items()))
            headers = [(b"content-type", b"multipart/form-data; boundary=XX")]
            body = (f'--XX\r\nContent-Disposition: form-data; name="{field}"; '
                    f'filename="{name}"\r\n\r\n').encode() + data + b"\r\n--XX--\r\n"
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                 "method": method, "scheme": "http", "path": path, "raw_path": path.encode(),
                 "query_string": b"", "headers": headers, "root_path": "",
                 "client": ("test", 1), "server": ("test", 80)}
        sent = []

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            sent.append(message)

        try:
            asyncio.run(app(scope, receive, send))
        except Exception:
            if not sent:
                return Reply(500, b"")
        return Reply(sent[0]["status"], b"".join(m.get("body", b"") for m in sent[1:]))

    def get(self, path):
        return self._call("GET", path)

    def post(self, path, json=None, files=None):
        return self._call("POST", path, json, files)

    def put(self, path, json=None):
        return self._call("PUT", path, json)

    def delete(self, path):
        return self._call("DELETE", path)

    def patch(self, path, json=None):
        return self._call("PATCH", path, json)


def account(*roles):
    user = MagicMock()
    user.id = uuid.uuid4()
    user.email = "person@example.com"
    user.role = roles[0]
    user.role_names = frozenset(r.lower() for r in roles)
    return user


class Base(unittest.TestCase):
    def setUp(self):
        self.db = AsyncMock()
        self.db.add = MagicMock()
        # Any query returns "nothing", so an unguarded route fails loudly, not silently.
        empty = MagicMock()
        empty.scalar_one_or_none.return_value = None
        empty.scalars.return_value.all.return_value = []
        empty.scalars.return_value.first.return_value = None
        empty.all.return_value = []
        self.db.execute.return_value = empty
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = Client()

    def tearDown(self):
        app.dependency_overrides.clear()

    def login(self, *roles):
        app.dependency_overrides[get_current_user] = lambda: account(*roles)


EMAIL = {"to_email": "a@example.com", "subject": "s", "body": "b"}
EMPLOYEE = {"email": "new@example.com", "password": "long-enough-1"}


class AnonymousIsRejected(Base):
    def test_email_employee_and_resume_need_login(self):
        for path, kwargs in [
            ("/api/v1/emails/send", {"json": EMAIL}),
            ("/api/emails/send", {"json": EMAIL}),
            ("/api/v1/auth/create-employee", {"json": EMPLOYEE}),
            ("/api/auth/create-employee", {"json": EMPLOYEE}),
            ("/api/v1/resumes/parse", {"files": {"file": ("a.json", b"{}")}}),
        ]:
            with self.subTest(path=path):
                self.assertIn(self.client.post(path, **kwargs).status_code, (401, 403))
        self.db.add.assert_not_called()


class CandidateIsLimited(Base):
    def test_cannot_send_email_or_create_accounts(self):
        self.login("Candidate")
        self.assertEqual(self.client.post("/api/v1/emails/send", json=EMAIL).status_code, 403)
        self.assertEqual(
            self.client.post("/api/v1/auth/create-employee", json=EMPLOYEE).status_code, 403
        )

    def test_cannot_read_internal_data(self):
        self.login("Candidate")
        for path in ("/api/v1/users", "/api/v1/clients", "/api/v1/projects",
                     "/api/v1/teams", f"/api/v1/projects/{uuid.uuid4()}/tasks"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)

    def test_cannot_notify_someone_else(self):
        self.login("Candidate")
        body = {"user_id": str(uuid.uuid4()), "title": "t", "message": "m"}
        self.assertEqual(self.client.post("/api/v1/notifications", json=body).status_code, 403)
        self.db.add.assert_not_called()

    def test_employee_cannot_change_roles(self):
        self.login("Junior_Frontend")  # holds no 'manage_roles' permission
        body = {"user_id": str(uuid.uuid4()), "role_id": str(uuid.uuid4())}
        self.assertEqual(self.client.post("/api/v1/roles/assign", json=body).status_code, 403)
        self.db.commit.assert_not_awaited()

    def test_hr_cannot_hand_out_an_admin_role(self):
        from fastapi import HTTPException
        from app.schemas.user import AssignRoleRequest
        from app.services import auth_service

        target = MagicMock(id=uuid.uuid4())
        cto_role = MagicMock(id=uuid.uuid4())
        cto_role.name = "CTO"
        self.db.get.side_effect = [target, cto_role]  # User lookup, then Role lookup
        hr = account("HR_Manager")
        payload = AssignRoleRequest(user_id=target.id, role_id=cto_role.id)
        with self.assertRaises(HTTPException) as caught:
            asyncio.run(auth_service.AuthService.assign_role(payload, hr, self.db))
        self.assertEqual(caught.exception.status_code, 403)
        self.db.commit.assert_not_awaited()

    def _role(self, name):
        role = MagicMock(id=uuid.uuid4())
        role.name = name
        return role

    def _names_result(self, *names):
        res = MagicMock()
        res.scalars.return_value.all.return_value = list(names)
        res.scalar_one_or_none.return_value = None
        return res

    def _call(self, name, *args):
        from fastapi import HTTPException
        from app.services import auth_service

        with self.assertRaises(HTTPException) as caught:
            asyncio.run(getattr(auth_service.AuthService, name)(*args))
        self.assertEqual(caught.exception.status_code, 403)
        self.db.commit.assert_not_awaited()

    def test_nobody_changes_their_own_role(self):
        from app.schemas.user import AssignRoleRequest

        hr = account("HR_Manager")
        intern = self._role("Intern")
        self.db.get.side_effect = [MagicMock(id=hr.id), intern]
        self._call("assign_role", AssignRoleRequest(user_id=hr.id, role_id=intern.id), hr, self.db)

    def test_hr_cannot_demote_a_cto(self):
        from app.schemas.user import AssignRoleRequest

        hr, cto_id, intern = account("HR_Manager"), uuid.uuid4(), self._role("Intern")
        self.db.get.side_effect = [MagicMock(id=cto_id), intern]
        self.db.execute.side_effect = [self._names_result(), self._names_result("CTO")]
        self._call("assign_role", AssignRoleRequest(user_id=cto_id, role_id=intern.id), hr, self.db)

    def test_hr_cannot_revoke_an_admin_role(self):
        from app.schemas.user import AssignRoleRequest

        hr, cto_role = account("HR_Manager"), self._role("CTO")
        self.db.get.side_effect = [cto_role]
        self._call("revoke_role", AssignRoleRequest(user_id=uuid.uuid4(), role_id=cto_role.id), hr, self.db)

    def test_hr_cannot_edit_permissions_of_an_admin_role_or_their_own_role(self):
        from app.schemas.user import AttachPermissionRequest

        hr = account("HR_Manager")
        body = AttachPermissionRequest(permission_id=uuid.uuid4())
        for role in (self._role("CTO"), self._role("HR_Manager")):
            self.db.get.side_effect = [role]
            self._call("attach_permission", role.id, body, hr, self.db)
            self.db.get.side_effect = [role]
            self._call("detach_permission", role.id, body.permission_id, hr, self.db)

    def test_cto_may_still_change_roles(self):
        from app.schemas.user import AssignRoleRequest
        from app.services import auth_service

        cto, target, intern = account("CTO"), MagicMock(id=uuid.uuid4()), self._role("Intern")
        self.db.get.side_effect = [target, intern]
        self.db.refresh = AsyncMock()
        try:
            asyncio.run(auth_service.AuthService.assign_role(
                AssignRoleRequest(user_id=target.id, role_id=intern.id), cto, self.db))
        except Exception:
            pass  # the response model needs real rows; the guard is what matters here
        self.db.commit.assert_awaited()

    def test_hr_role_from_rbac_table_is_case_insensitive(self):
        self.login("HR_Manager")
        self.assertEqual(self.client.get("/api/v1/clients").status_code, 200)


class OnlyProjectMembersRead(Base):
    def test_outsider_is_refused_on_project_task_and_team_reads(self):
        project = MagicMock(manager_id=uuid.uuid4())  # not the caller; nothing else links the caller
        self.db.get.return_value = project
        self.login("Intern")
        pid, tid = uuid.uuid4(), uuid.uuid4()
        for path in (f"/api/v1/projects/{pid}/tasks", f"/api/v1/projects/{pid}/tasks/{tid}",
                     f"/api/v1/projects/{pid}/teams"):
            self.assertEqual(self.client.get(path).status_code, 403, path)


class NoSelfReview(Base):
    def test_submitter_cannot_review_their_own_submission(self):
        from app.models.task import TaskStatus
        from app.schemas.submission import TaskReviewRequest
        from app.services.submission_service import SubmissionService

        me = account("CTO")
        self.db.get.return_value = MagicMock(status=TaskStatus.InReview, assigned_by=uuid.uuid4())
        found = MagicMock()
        found.scalar_one_or_none.return_value = me.id  # the latest submission is mine
        self.db.execute.return_value = found
        payload = MagicMock(spec=TaskReviewRequest)
        with self.assertRaises(HTTPException) as caught:
            asyncio.run(SubmissionService.review_task(uuid.uuid4(), payload, me, self.db))
        self.assertEqual(caught.exception.status_code, 403)


class ProjectEditNeedsDeletePermission(Base):
    def test_project_edit_and_delete_need_project_delete(self):
        self.login("Head_of_Operations")  # may create projects, not delete them
        pid = uuid.uuid4()
        body = {"project_name": "X"}
        self.assertEqual(self.client.put(f"/api/v1/projects/{pid}", json=body).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/v1/projects/{pid}").status_code, 403)


class ProjectEditWorks(Base):
    def test_update_project_does_not_crash(self):
        from app.services.project_service import ProjectService
        from app.api.v1.routers.project_router import require_project_delete

        now = "2026-01-01T00:00:00Z"
        project = MagicMock(
            project_id=uuid.uuid4(), project_name="Old", project_code="P1", description="d",
            status="Planned", manager_id=uuid.uuid4(), client_id=uuid.uuid4(),
            start_date=date(2026, 1, 1), end_date=date(2026, 2, 1), created_at=now, updated_at=now,
        )
        found = MagicMock()
        found.scalar_one_or_none.return_value = project
        self.db.execute.return_value = found
        app.dependency_overrides[require_project_delete] = lambda: account("CTO")
        app.dependency_overrides[get_current_user] = lambda: account("CTO")

        reply = self.client.put(
            f"/api/v1/projects/{project.project_id}", json={"project_name": "New"}
        )
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(project.project_name, "New")


class NoNPlusOne(Base):
    def test_user_list_cost_does_not_grow_with_users(self):
        from app.models.user import User

        users = [User(id=uuid.uuid4(), email=f"u{i}@example.com",
                      raw_app_meta_data={}, raw_user_meta_data={}) for i in range(5)]
        for u in users:
            u.created_at = __import__("datetime").datetime(2026, 1, 1)
        found_users, found_roles, found_perms = MagicMock(), MagicMock(), MagicMock()
        found_users.scalars.return_value.all.return_value = users
        found_roles.all.return_value = [(u.id, "HR", "HR") for u in users]
        found_perms.all.return_value = [(u.id, "read") for u in users]
        self.db.execute.side_effect = [found_users, found_roles, found_perms]
        self.login("HR")

        reply = self.client.get("/api/v1/users")
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(len(reply.json()), 5)
        self.assertEqual(self.db.execute.await_count, 3)  # users, roles, permissions: not 1 + 5N


if __name__ == "__main__":
    unittest.main()
