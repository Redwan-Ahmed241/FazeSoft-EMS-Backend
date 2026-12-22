"""Verification, session tokens, rate limit."""
import asyncio
import unittest
from unittest.mock import MagicMock

from fastapi import HTTPException

from app.core import rate_limit
from app.core.auth import create_access_token, get_current_user
from test_security import Base, account


def unverified(*roles):
    user = account(*roles)
    user.email_confirmed_at = None
    return user


class Verification(Base):
    def test_unverified_applicant_cannot_read_records_matched_by_email(self):
        app_user = unverified("Candidate")
        from app.main import app
        app.dependency_overrides[get_current_user] = lambda: app_user
        for path in ("/api/v1/candidates", "/api/v1/interviews"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)

    def test_verified_applicant_and_employee_can(self):
        for role in ("Candidate", "Junior_Backend"):
            user = account(role) if role == "Candidate" else unverified(role)
            from app.main import app
            app.dependency_overrides[get_current_user] = lambda: user
            with self.subTest(role=role):
                self.assertEqual(self.client.get("/api/v1/interviews").status_code, 200)

    def test_verification_link_is_not_a_login(self):
        token = create_access_token({"sub": "x", "purpose": "verify-email"})
        with self.assertRaises(HTTPException) as caught:
            asyncio.run(get_current_user(MagicMock(credentials=token), self.db))
        self.assertEqual(caught.exception.status_code, 401)
        self.db.execute.assert_not_awaited()


class RateLimit(Base):
    def test_blocks_only_after_the_limit(self):
        result = MagicMock()
        self.db.execute.return_value = result
        result.scalar_one.return_value = 10
        asyncio.run(rate_limit.hit(self.db, "k", 10, 60))
        result.scalar_one.return_value = 11
        with self.assertRaises(HTTPException) as caught:
            asyncio.run(rate_limit.hit(self.db, "k", 10, 60))
        self.assertEqual(caught.exception.status_code, 429)

    def test_login_is_limited_before_the_password_is_checked(self):
        result = MagicMock()
        result.scalar_one.return_value = 999
        self.db.execute.return_value = result
        body = {"email": "a@example.com", "password": "whatever1"}
        self.assertEqual(self.client.post("/api/v1/auth/login", json=body).status_code, 429)
        self.assertEqual(self.db.execute.await_count, 1)


if __name__ == "__main__":
    unittest.main()
