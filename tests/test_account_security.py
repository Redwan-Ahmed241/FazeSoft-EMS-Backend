"""Password reset, OTP and account deletion rules. Run: python -m unittest discover -s tests"""
import asyncio
import os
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
from app.schemas.user import DeleteAccountRequest, ForgotPasswordRequest, VerifyOTPRequest  # noqa: E402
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
