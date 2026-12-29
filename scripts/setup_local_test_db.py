"""
scripts/setup_local_test_db.py — Initialize and seed a local SQLite database
for manual testing of Forgot Password (OTP) and Account Deletion flows without
touching PostgreSQL/Supabase or modifying anything inside app/.

Usage:
    python scripts/setup_local_test_db.py
    python scripts/setup_local_test_db.py --reset
"""
import argparse
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import JSON, TypeDecorator, Uuid, create_engine, event, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.auth import create_access_token, get_password_hash
from app.core.database import Base
from app.models.password_reset_otp import PasswordResetOTP
from app.models.role_permission import Permission, Role, RolePermission, UserRole
from app.models.user import User

DEFAULT_DB_PATH = PROJECT_ROOT / "local_test.db"

LOCAL_TABLES = [
    User.__table__,
    PasswordResetOTP.__table__,
    Role.__table__,
    Permission.__table__,
    RolePermission.__table__,
    UserRole.__table__,
]

_COMPAT_CONFIGURED = False


class _SQLiteUUID(TypeDecorator):
    """Portable UUID type for SQLite that accepts both str and uuid.UUID binds."""

    impl = Uuid(as_uuid=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            return uuid.UUID(value)
        return value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            return uuid.UUID(value)
        return value


def _attach_utc(target, _context, _attrs=None) -> None:
    """SQLite drops tzinfo on DateTime columns; re-attach UTC on load."""
    for attr in ("created_at", "expires_at", "deleted_at", "banned_until"):
        if hasattr(target, attr):
            val = getattr(target, attr)
            if isinstance(val, datetime) and val.tzinfo is None:
                setattr(target, attr, val.replace(tzinfo=timezone.utc))


def configure_sqlite_compat() -> None:
    """
    Adapt Postgres-only column types (PG UUID, JSONB) in memory for SQLite only.
    Does not modify any source files in app/.
    """
    global _COMPAT_CONFIGURED
    if _COMPAT_CONFIGURED:
        return

    for table in LOCAL_TABLES:
        for col in table.columns:
            if isinstance(col.type, PG_UUID):
                col.type = _SQLiteUUID() if col.type.as_uuid else Uuid(as_uuid=False)
            elif isinstance(col.type, JSONB):
                col.type = JSON()

    event.listen(User, "load", _attach_utc)
    event.listen(User, "refresh", _attach_utc)
    event.listen(PasswordResetOTP, "load", _attach_utc)
    event.listen(PasswordResetOTP, "refresh", _attach_utc)
    _COMPAT_CONFIGURED = True


def create_local_engine(db_path: Path = DEFAULT_DB_PATH):
    """Create a sync SQLite engine mapping Supabase's 'auth' schema to SQLite default."""
    configure_sqlite_compat()
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine.execution_options(schema_translate_map={"auth": None})


def setup_local_test_db(
    db_path: Path = DEFAULT_DB_PATH,
    reset: bool = False,
) -> dict:
    """Create local SQLite tables and seed test users idempotently."""
    configure_sqlite_compat()

    if reset and db_path.exists():
        os.remove(db_path)

    engine = create_local_engine(db_path)
    Base.metadata.create_all(bind=engine, tables=LOCAL_TABLES)

    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    oauth_token: Optional[str] = None

    with SessionLocal() as db:
        # Ensure roles exist
        intern_role = db.execute(
            select(Role).where(Role.name == "Intern")
        ).scalar_one_or_none()
        if not intern_role:
            intern_role = Role(
                name="Intern",
                role_desc="Intern",
                description="Local test Intern role",
            )
            db.add(intern_role)
            db.flush()

        candidate_role = db.execute(
            select(Role).where(Role.name == "Candidate")
        ).scalar_one_or_none()
        if not candidate_role:
            candidate_role = Role(
                name="Candidate",
                role_desc="Candidate",
                description="Local test Candidate role",
            )
            db.add(candidate_role)
            db.flush()

        # 1. Password-based test user
        pw_user = db.execute(
            select(User).where(User.email == "test@example.com")
        ).scalar_one_or_none()
        if not pw_user:
            pw_user = User(
                email="test@example.com",
                encrypted_password=get_password_hash("Password123!"),
                raw_user_meta_data={
                    "full_name": "Test User",
                    "job_title": "QA Engineer",
                },
                raw_app_meta_data={"role": "Intern"},
                created_at=datetime.now(timezone.utc),
            )
            db.add(pw_user)
            db.flush()
            db.add(UserRole(user_id=pw_user.id, role_id=intern_role.id))

        # 2. Passwordless / OAuth test user (encrypted_password = NULL)
        oauth_user = db.execute(
            select(User).where(User.email == "oauth@example.com")
        ).scalar_one_or_none()
        if not oauth_user:
            oauth_user = User(
                email="oauth@example.com",
                encrypted_password=None,
                raw_user_meta_data={
                    "full_name": "OAuth Test User",
                    "job_title": "OAuth Tester",
                },
                raw_app_meta_data={"role": "Intern"},
                created_at=datetime.now(timezone.utc),
            )
            db.add(oauth_user)
            db.flush()
            db.add(UserRole(user_id=oauth_user.id, role_id=intern_role.id))

        db.commit()
        oauth_token = create_access_token(data={"sub": str(oauth_user.id)})

    engine.dispose()

    return {
        "db_path": str(db_path),
        "password_user": {"email": "test@example.com", "password": "Password123!"},
        "oauth_user": {"email": "oauth@example.com", "access_token": oauth_token},
    }


def _print_summary(info: dict) -> None:
    print("=" * 68)
    print(f"Local SQLite test DB ready: {info['db_path']}")
    print("-" * 68)
    print("Seeded Users:")
    print(f"  1) Password user : {info['password_user']['email']} / {info['password_user']['password']}")
    print(f"  2) OAuth user    : {info['oauth_user']['email']} (encrypted_password = NULL)")
    print("-" * 68)
    print("OAuth User Bearer Token (for testing /auth/me/delete-otp & DELETE /auth/me):")
    print(f"  {info['oauth_user']['access_token']}")
    print("=" * 68)


def main() -> None:
    parser = argparse.ArgumentParser(description="Setup local SQLite test database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete and recreate local_test.db from scratch.",
    )
    args = parser.parse_args()
    info = setup_local_test_db(DEFAULT_DB_PATH, reset=args.reset)
    _print_summary(info)


if __name__ == "__main__":
    main()
