"""Refuse an edit that would overwrite a change made since the client loaded the row."""
from typing import Any, Mapping, Optional

from fastapi import HTTPException, status
from fastapi.encoders import jsonable_encoder


def ensure_unchanged(row: Any, updates: Mapping[str, Any], expected: Optional[Mapping[str, Any]]) -> None:
    """
    `expected` holds the values the client's edit started from, as the API returned them.
    A field conflicts when the row no longer holds that value and does not already hold
    the new one. Clients that send no expectation are not checked, and neither is an empty
    column: screens show a default there, so there is nobody's value to overwrite.
    """
    if not expected:
        return
    changed = []
    for field, value in updates.items():
        if field not in expected:
            continue
        current = jsonable_encoder(getattr(row, field))
        if current is None:
            continue
        if current != expected[field] and current != jsonable_encoder(value):
            changed.append(field)
    if changed:
        names = ", ".join(name.replace("_", " ") for name in changed)
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Someone else changed: {names}.")
