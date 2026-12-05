"""Short names for common endpoint parameters."""

import uuid
from typing import Annotated, TypeVar

from fastapi import Depends, Header, Query
from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.common import decode_cursor, encode_cursor

Db = Annotated[Session, Depends(get_db)]
IdempotencyKey = Annotated[uuid.UUID, Header(alias="Idempotency-Key")]

Row = TypeVar("Row")


class PageParams:
    """?limit= and ?cursor= of list endpoints."""

    def __init__(self, limit: Annotated[int, Query(ge=1, le=100)] = 20, cursor: str | None = None):
        self.limit = limit
        self.offset = decode_cursor(cursor)

    def fetch(self, db: Session, query: "Select[tuple[Row]]") -> tuple[list[Row], str | None]:
        """Read one row more than needed, to know whether there is a next page."""
        rows = list(db.scalars(query.offset(self.offset).limit(self.limit + 1)))
        has_more = len(rows) > self.limit
        return rows[: self.limit], encode_cursor(self.offset + self.limit) if has_more else None


Paging = Annotated[PageParams, Depends()]
