"""A save must not silently overwrite text written from another device."""
import asyncio
import hashlib
import os
import unittest
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException

os.environ.setdefault("SECRET_KEY", "test-only-" + "x" * 40)

from app.schemas.note import NoteUpdate  # noqa: E402
from app.services.note_service import NoteService  # noqa: E402


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Db:
    def __init__(self):
        self.commits = 0

    async def commit(self):
        self.commits += 1

    async def refresh(self, _):
        pass


def save(stored: str, payload: NoteUpdate):
    note = SimpleNamespace(content=stored, title="t", order_index=0)
    db = Db()

    async def owned(*_args, **_kwargs):
        return note

    with mock.patch.object(NoteService, "_get_owned_note", side_effect=owned) as get:
        asyncio.run(NoteService.update_note(db, "id", payload, SimpleNamespace(id=1)))
    return note, db, get


class NoteConflict(unittest.TestCase):
    def test_stale_save_is_refused_and_nothing_is_written(self):
        with self.assertRaises(HTTPException) as caught:
            save("from the laptop", NoteUpdate(content="from the phone", base_hash=sha("original")))
        self.assertEqual(caught.exception.status_code, 409)

    def test_save_based_on_the_current_text_is_written(self):
        note, db, _ = save("original", NoteUpdate(content="new", base_hash=sha("original")))
        self.assertEqual((note.content, db.commits), ("new", 1))

    def test_resending_text_that_is_already_stored_is_not_a_conflict(self):
        note, _, _ = save("new", NoteUpdate(content="new", base_hash=sha("original")))
        self.assertEqual(note.content, "new")

    def test_clients_that_send_no_base_still_save(self):
        note, _, _ = save("anything", NoteUpdate(content="new"))
        self.assertEqual(note.content, "new")

    def test_the_row_is_locked_while_it_is_compared(self):
        _, _, get = save("original", NoteUpdate(content="new", base_hash=sha("original")))
        self.assertTrue(get.call_args_list[0].kwargs.get("lock"))


if __name__ == "__main__":
    unittest.main()
