"""Password reset, OTP and account deletion rules. Run: python -m unittest discover -s tests"""
import asyncio
import importlib
import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")

from fastapi import HTTPException  # noqa: E402

from app.core import rate_limit  # noqa: E402
from app.core.auth import (  # noqa: E402
    create_access_token,
    create_password_reset_token,
    get_current_user,
    get_password_hash,
    password_fingerprint,
)
from app.schemas.user import (  # noqa: E402
    DeleteAccountRequest,
    EmployeeCreate,
    ForgotPasswordRequest,
    UserCreate,
    VerifyOTPRequest,
)
from app.services import auth_service  # noqa: E402
from app.services.auth_service import AuthService, GENERIC_OTP_ERROR  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def run(coro):
    return asyncio.run(coro)


def user(password="secret1", **extra):
    hashed = get_password_hash(password) if password else None
    data = dict(
        id="11111111-1111-1111-1111-111111111111",
        email="a@example.com",
        full_name="Ann",
        role="Candidate",
        encrypted_password=hashed,
        hashed_password=hashed,
        is_active=True,
        deleted_at=None,
        raw_app_meta_data={},
    )
    data.update(extra)
    return SimpleNamespace(**data)


def db_returning(found):
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = found
    db.execute.return_value = result
    return db


def bearer(token):
    return MagicMock(credentials=token)


class Sessions(unittest.TestCase):
    def test_reset_token_is_not_a_login(self):
        token = create_password_reset_token("u", "a@example.com", "otp")
        db = db_returning(user())
        with self.assertRaises(HTTPException) as caught:
            run(get_current_user(bearer(token), db))
        self.assertEqual(caught.exception.status_code, 401)
        db.execute.assert_not_awaited()

    def test_token_from_before_a_password_change_stops_working(self):
        u = user()
        old = create_access_token({"sub": u.id, "pwv": password_fingerprint("old-hash")})
        with self.assertRaises(HTTPException) as caught:
            run(get_current_user(bearer(old), db_returning(u)))
        self.assertEqual(caught.exception.status_code, 401)

    def test_current_and_older_tokens_still_work(self):
        u = user()
        current = create_access_token({"sub": u.id, "pwv": password_fingerprint(u.encrypted_password)})
        legacy = create_access_token({"sub": u.id})  # issued before the claim existed
        for token in (current, legacy):
            self.assertIs(run(get_current_user(bearer(token), db_returning(u))), u)


class ResetFlow(unittest.TestCase):
    def test_every_code_failure_gets_the_same_answer(self):
        payload = VerifyOTPRequest(email="a@example.com", otp="123456")
        for error in (HTTPException(400, "Invalid OTP. 3 attempt(s) remaining."), HTTPException(429, "Maximum verification attempts exceeded."), HTTPException(400, "OTP has expired.")):
            with self.subTest(error=error.detail), patch.object(auth_service, "_verify_latest_otp", AsyncMock(side_effect=error)):
                with self.assertRaises(HTTPException) as caught:
                    run(AuthService.verify_otp(AsyncMock(), payload))
                self.assertEqual((caught.exception.status_code, caught.exception.detail), (400, GENERIC_OTP_ERROR))

    def test_unknown_address_does_the_same_work_and_sends_nothing(self):
        tasks = MagicMock()
        with patch.object(auth_service, "get_password_hash", return_value="x") as hashing:
            out = run(AuthService.forgot_password(db_returning(None), ForgotPasswordRequest(email="x@example.com"), tasks))
        self.assertIn("If an account", out.message)
        hashing.assert_called_once()
        tasks.add_task.assert_not_called()

    def test_known_address_sends_after_the_response_not_during_it(self):
        tasks = MagicMock()
        u = user()
        send = AsyncMock()
        with patch.object(auth_service, "_issue_otp", AsyncMock(return_value=("123456", "otp-id"))), \
                patch.object(auth_service.EmailService, "send_password_reset_otp_email", send):
            out = run(AuthService.forgot_password(db_returning(u), ForgotPasswordRequest(email=u.email), tasks))
        self.assertIn("If an account", out.message)
        tasks.add_task.assert_called_once()
        send.assert_not_awaited()

    def test_issuing_a_code_locks_the_user_row(self):
        db = AsyncMock()
        latest = MagicMock()
        latest.scalar_one_or_none.return_value = None
        db.execute.return_value = latest
        db.add = MagicMock()
        run(auth_service._issue_otp(db, user(), "password_reset"))
        first_sql = str(db.execute.await_args_list[0].args[0])
        self.assertIn("FOR UPDATE", first_sql)


class Deletion(unittest.TestCase):
    def test_wrong_password_is_not_a_401(self):
        u = user()
        with self.assertRaises(HTTPException) as caught:
            run(AuthService.delete_me(AsyncMock(), u, DeleteAccountRequest(password="nope")))
        self.assertEqual(caught.exception.status_code, 400)
        self.assertIsNone(u.deleted_at)

    def test_deleting_frees_the_email_and_mails_the_original(self):
        u = user()
        send = AsyncMock()
        with patch.object(auth_service.EmailService, "send_account_deleted_email", send):
            run(AuthService.delete_me(AsyncMock(), u, DeleteAccountRequest(password="secret1")))
        self.assertIsNotNone(u.deleted_at)
        self.assertNotEqual(u.email, "a@example.com")
        self.assertTrue(u.email.endswith("@deleted.invalid"))
        self.assertEqual(send.await_args.kwargs["recipient_email"], "a@example.com")


def db_with_admins(*ids):
    db = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = list(ids)
    db.execute.return_value = result
    return db


class AdminDeletion(unittest.TestCase):
    def delete(self, db, u):
        with patch.object(auth_service.EmailService, "send_account_deleted_email", AsyncMock()):
            run(AuthService.delete_me(db, u, DeleteAccountRequest(password="secret1")))

    def test_the_only_admin_cannot_leave(self):
        u = user(role_names=frozenset({"cto"}))
        with self.assertRaises(HTTPException) as caught:
            self.delete(db_with_admins(u.id), u)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertIsNone(u.deleted_at)

    def test_an_admin_can_leave_when_another_remains(self):
        u = user(role_names=frozenset({"cto"}))
        db = db_with_admins(u.id, "22222222-2222-2222-2222-222222222222")
        self.delete(db, u)
        self.assertIsNotNone(u.deleted_at)
        self.assertIn("FOR UPDATE", str(db.execute.await_args_list[0].args[0]))

    def test_the_old_address_is_kept_for_restoring(self):
        u = user()
        self.delete(AsyncMock(), u)
        self.assertEqual(u.raw_app_meta_data["deleted_email"], "a@example.com")

    def test_password_guesses_are_limited_before_they_are_checked(self):
        auth_router = importlib.import_module("app.api.v1.routers.auth_router")

        service = AsyncMock()
        with patch.object(rate_limit, "hit", AsyncMock(side_effect=HTTPException(429))), \
                patch.object(auth_router.AuthService, "delete_me", service):
            with self.assertRaises(HTTPException) as caught:
                run(auth_router.delete_me(DeleteAccountRequest(password="x"), user(), AsyncMock()))
        self.assertEqual(caught.exception.status_code, 429)
        service.assert_not_awaited()


class CaseVariants(unittest.TestCase):
    def test_signup_and_staff_creation_reject_a_case_variant(self):
        for create, payload in (
            (AuthService.signup, UserCreate(email="A@example.com", password="secret1")),
            (AuthService.create_employee, EmployeeCreate(email="A@example.com", password="secret1")),
        ):
            db = db_returning(user())
            with self.assertRaises(HTTPException) as caught:
                run(create(db, payload))
            self.assertEqual(caught.exception.status_code, 409)
            self.assertIn("lower(auth.users.email)", str(db.execute.await_args.args[0]))

    def test_reset_lookup_cannot_fail_on_two_matches(self):
        db = db_returning(None)
        run(AuthService.forgot_password(db, ForgotPasswordRequest(email="a@example.com"), MagicMock()))
        sql = str(db.execute.await_args.args[0])
        self.assertIn("ORDER BY", sql)
        self.assertIn("LIMIT", sql)

    def test_throttled_request_costs_the_same(self):
        with patch.object(auth_service, "_issue_otp", AsyncMock(return_value=None)), \
                patch.object(auth_service, "get_password_hash", return_value="x") as hashing:
            run(AuthService.forgot_password(db_returning(user()), ForgotPasswordRequest(email="a@example.com"), MagicMock()))
        hashing.assert_called_once()


class LocalServer(unittest.TestCase):
    def test_rate_limited_routes_work_on_sqlite(self):
        code = (
            "import tempfile, pathlib, run_local_test as r\n"
            "import sys; sys.path.insert(0, 'tests'); from test_security import Client\n"
            "r.configure_local_app(pathlib.Path(tempfile.mkdtemp()) / 't.db')\n"
            "c = Client()\n"
            "body = {'email': 'test@example.com', 'password': 'Password123!'}\n"
            "assert c.post('/api/auth/login', json=body).status_code == 200\n"
            "assert c.post('/api/auth/forgot-password', json={'email': body['email']}).status_code == 200\n"
            "new = {'email': 'new@example.com', 'password': 'secret12'}\n"
            "assert c.post('/api/auth/signup', json=new).status_code == 201\n"
        )
        env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])


class Limits(unittest.TestCase):
    def test_blocks_only_after_the_limit(self):
        db = AsyncMock()
        result = MagicMock()
        db.execute.return_value = result
        result.scalar_one.return_value = 5
        run(rate_limit.hit(db, "k", 5, 60))
        result.scalar_one.return_value = 6
        with self.assertRaises(HTTPException) as caught:
            run(rate_limit.hit(db, "k", 5, 60))
        self.assertEqual(caught.exception.status_code, 429)


class Setup(unittest.TestCase):
    def test_both_scripts_close_the_new_tables_to_the_public_key(self):
        for name in ("scripts/create_password_reset_otps_table.py", "scripts/update_db_schema.py"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for table in ("password_reset_otps", "rate_limit"):
                with self.subTest(script=name, table=table):
                    self.assertIn(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY", text)
                    self.assertIn(f"REVOKE ALL ON public.{table} FROM anon", text)


if __name__ == "__main__":
    unittest.main()
