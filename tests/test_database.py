"""
Engine settings for the Supabase pooler. No database needed.

Run from backend/:  python -m unittest discover -s tests -v
"""
import unittest

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import engine_options

POOLER_URL = "postgresql+asyncpg://postgres.ref:pw@aws-1-ap-south-1.pooler.supabase.com:6543/postgres"
LOCAL_URL = "postgresql+asyncpg://postgres:pw@localhost:5432/fazesoft_ems"


class PreparedStatementNames(unittest.TestCase):
    def test_every_statement_gets_a_new_name(self):
        for url in (POOLER_URL, LOCAL_URL):
            name_func = engine_options(url)["connect_args"].get("prepared_statement_name_func")
            self.assertIsNotNone(name_func, url)
            names = {name_func() for _ in range(1000)}
            self.assertEqual(len(names), 1000, url)

    def test_statement_cache_stays_off(self):
        self.assertEqual(engine_options(POOLER_URL)["connect_args"]["prepared_statement_cache_size"], 0)

    def test_asyncpgs_own_statement_cache_stays_off(self):
        # Without this, asyncpg's internal queries (e.g. JSON codec setup on
        # every new connection) still use auto-incrementing names and can
        # collide on the pooler, even though our own queries are covered above.
        self.assertEqual(engine_options(POOLER_URL)["connect_args"]["statement_cache_size"], 0)


class PoolChoice(unittest.TestCase):
    def test_pooler_url_uses_null_pool(self):
        engine = create_async_engine(POOLER_URL, **engine_options(POOLER_URL))
        self.assertIsInstance(engine.pool, NullPool)

    def test_local_url_keeps_app_pool(self):
        engine = create_async_engine(LOCAL_URL, **engine_options(LOCAL_URL))
        self.assertNotIsInstance(engine.pool, NullPool)
        self.assertEqual(engine.pool.size(), 15)


if __name__ == "__main__":
    unittest.main()
