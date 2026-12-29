"""
run_local_test.py — Run FazeSoft-EMS-Backend locally against SQLite (local_test.db)
with emails/OTPs printed directly to the terminal console.

Leaves app/ and PostgreSQL/Supabase configuration completely untouched.

Usage:
    python run_local_test.py
    python run_local_test.py --reset --port 8000
"""
import argparse
import sys
from pathlib import Path
from typing import AsyncGenerator

import uvicorn
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.core import rate_limit
from app.core.database import get_db
from app.main import app
from app.services import verification
from app.services.email_service import EmailService
from scripts.setup_local_test_db import (
    DEFAULT_DB_PATH,
    _print_summary,
    create_local_engine,
    setup_local_test_db,
)


class _AsyncSessionAdapter:
    """Minimal async wrapper around a sync SQLAlchemy Session for local SQLite testing."""

    def __init__(self, session):
        self._session = session

    async def execute(self, statement, *args, **kwargs):
        return self._session.execute(statement, *args, **kwargs)

    async def get(self, entity, ident):
        return self._session.get(entity, ident)

    async def delete(self, instance) -> None:
        self._session.delete(instance)

    def add(self, instance) -> None:
        self._session.add(instance)

    def add_all(self, instances) -> None:
        self._session.add_all(instances)

    async def commit(self) -> None:
        self._session.commit()

    async def flush(self) -> None:
        self._session.flush()

    async def refresh(self, instance) -> None:
        self._session.refresh(instance)

    async def rollback(self) -> None:
        self._session.rollback()

    async def close(self) -> None:
        self._session.close()


async def _console_dispatch_email(
    recipient_email: str,
    subject: str,
    plain_text: str,
    html_content: str,
    from_name: str = "FazeSoft EMS",
    log_context: str = "email",
) -> bool:
    """Print outgoing emails (including 6-digit OTPs) straight to the terminal."""
    print("\n" + "=" * 68, flush=True)
    print(f"[LOCAL MOCK EMAIL] {log_context}", flush=True)
    print(f"From    : {from_name}", flush=True)
    print(f"To      : {recipient_email}", flush=True)
    print(f"Subject : {subject}", flush=True)
    print("-" * 68, flush=True)
    print(plain_text, flush=True)
    print("=" * 68 + "\n", flush=True)
    return True


async def _no_rate_limit(db, key: str, limit: int, window: int) -> None:
    """The real limiter uses Postgres-only SQL."""


async def _console_verification_link(user) -> None:
    print(f"[LOCAL MOCK EMAIL] verification for {user.email} skipped", flush=True)


def configure_local_app(db_path: Path = DEFAULT_DB_PATH, reset: bool = False) -> dict:
    """Initialize SQLite DB, override FastAPI get_db, and patch email dispatch to console."""
    info = setup_local_test_db(db_path=db_path, reset=reset)
    local_engine = create_local_engine(db_path)
    LocalSession = sessionmaker(bind=local_engine, expire_on_commit=False)

    async def _override_get_db() -> AsyncGenerator[_AsyncSessionAdapter, None]:
        session = LocalSession()
        adapter = _AsyncSessionAdapter(session)
        try:
            yield adapter
        finally:
            await adapter.close()

    app.dependency_overrides[get_db] = _override_get_db
    EmailService._dispatch_email = staticmethod(_console_dispatch_email)
    rate_limit.hit = _no_rate_limit
    verification.send_link = _console_verification_link
    return info


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run FastAPI server against local_test.db with console email logging."
    )
    parser.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete and re-seed local_test.db before starting the server.",
    )
    args = parser.parse_args()

    info = configure_local_app(DEFAULT_DB_PATH, reset=args.reset)
    _print_summary(info)
    print(f"Starting local SQLite server at http://{args.host}:{args.port}")
    print(f"Swagger UI available at        http://{args.host}:{args.port}/docs")
    print("All outgoing emails/OTPs will be printed directly to this terminal.\n")

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
