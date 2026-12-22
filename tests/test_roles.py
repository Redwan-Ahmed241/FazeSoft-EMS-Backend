"""Roles are matched on role.name ("CTO"), never the display text role_desc."""
import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock

from app.core import auth
from app.main import app  # noqa: F401  (registers models)


class RoleColumn(unittest.TestCase):
    def test_roles_are_read_from_the_code_column(self):
        db = AsyncMock()
        result = MagicMock()
        result.scalars.return_value.all.return_value = ["CTO"]
        db.execute.return_value = result
        asyncio.run(auth._load_role_names(db, MagicMock(id=None, raw_app_meta_data={})))
        sql = str(db.execute.await_args.args[0])
        self.assertIn("role.name", sql)
        self.assertNotIn("role_desc", sql)


if __name__ == "__main__":
    unittest.main()
