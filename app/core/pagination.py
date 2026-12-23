"""
app/core/pagination.py — Bounded limit/offset paging for list endpoints.
"""
from dataclasses import dataclass

from fastapi import Query

DEFAULT_LIMIT = 200
MAX_LIMIT = 500


@dataclass(frozen=True)
class Page:
    limit: int = DEFAULT_LIMIT
    offset: int = 0

    def apply(self, stmt):
        """Bound a SELECT. The statement must already have a stable order_by."""
        return stmt.limit(self.limit).offset(self.offset)


def page_params(
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Max rows to return"),
    offset: int = Query(0, ge=0, description="Rows to skip"),
) -> Page:
    return Page(limit=limit, offset=offset)
