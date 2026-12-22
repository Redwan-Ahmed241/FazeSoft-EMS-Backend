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
        for path in ("/api/v1/auth/users", "/api/v1/clients", "/api/v1/projects",
                     "/api/v1/teams", f"/api/v1/projects/{uuid.uuid4()}/tasks"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)

    def test_cannot_notify_someone_else(self):
        self.login("Candidate")
        body = {"user_id": str(uuid.uuid4()), "title": "t", "message": "m"}
        self.assertEqual(self.client.post("/api/v1/notifications", json=body).status_code, 403)
        self.db.add.assert_not_called()

    def test_employee_cannot_change_roles(self):
        self.login("Junior_Frontend")  # holds no 'change_role' permission
        url = f"/api/v1/users/{uuid.uuid4()}/role"
        self.assertEqual(self.client.patch(url, json={"role_name": "CTO"}).status_code, 403)
        self.db.commit.assert_not_awaited()

    def test_hr_cannot_hand_out_an_admin_role(self):
        from unittest.mock import patch
        from fastapi import HTTPException
        from app.services import auth_service

        target = MagicMock(id=uuid.uuid4())
        found_user, found_role = MagicMock(), MagicMock()
        found_user.scalar_one_or_none.return_value = target
        found_role.scalars.return_value.first.return_value = MagicMock(name="x", id=uuid.uuid4())
        found_role.scalars.return_value.first.return_value.name = "CTO"
        self.db.execute.side_effect = [found_user, found_role]
        hr = account("HR_Manager")
        with patch.object(auth_service, "_resolve_rbac_role",
                          AsyncMock(return_value=("Intern", "Intern", "Intern", []))):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(auth_service.AuthService.change_user_role(uuid.uuid4(), "CTO", hr, self.db))
        self.assertEqual(caught.exception.status_code, 403)
        self.db.commit.assert_not_awaited()

    def test_hr_role_from_rbac_table_is_case_insensitive(self):
        self.login("HR_Manager")
        self.assertEqual(self.client.get("/api/v1/clients").status_code, 200)


class ProjectEditWorks(Base):
    def test_update_project_does_not_crash(self):
        from app.services.project_service import ProjectService
        from app.api.v1.routers.project_router import require_project_creator

        now = "2026-01-01T00:00:00Z"
        project = MagicMock(
            project_id=uuid.uuid4(), project_name="Old", project_code="P1", description="d",
            status="Planned", manager_id=uuid.uuid4(), client_id=uuid.uuid4(),
            start_date=date(2026, 1, 1), end_date=date(2026, 2, 1), created_at=now, updated_at=now,
        )
        found = MagicMock()
        found.scalar_one_or_none.return_value = project
        self.db.execute.return_value = found
        app.dependency_overrides[require_project_creator] = lambda: account("CTO")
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

        reply = self.client.get("/api/v1/auth/users")
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(len(reply.json()), 5)
        self.assertEqual(self.db.execute.await_count, 3)  # users, roles, permissions: not 1 + 5N


if __name__ == "__main__":
    unittest.main()
