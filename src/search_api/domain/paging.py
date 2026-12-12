"""Stateless continuations. Checksums bind scope and detect mistakes, never grant access."""

from base64 import b64decode, urlsafe_b64encode
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

MAX_PAGE_BYTES = 3_000_000


class InvalidCursor(Exception):
    """Malformed, mismatched or stale continuation."""


@dataclass
class Page[T]:
    items: list[T]
    cursor: str | None = None


def fit[T: BaseModel](rows: Sequence[T], limit: int) -> list[T]:
    """All individual resource models fit. Account for JSON separators and brackets."""
    size = 2
    items: list[T] = []
    for row in rows[:limit]:
        size += len(row.model_dump_json().encode()) + 1
        if size > MAX_PAGE_BYTES:
            break
        items.append(row)
    return items


class Position(BaseModel, frozen=True, extra="forbid"):
    def token(self, scope: str) -> str:
        data = self.model_dump_json().encode()
        digest = sha256(scope.encode() + b"\0" + data).digest()[:16]
        return urlsafe_b64encode(digest + data).decode().rstrip("=")

    @classmethod
    def parse(cls, token: str, scope: str) -> Self:
        try:
            raw = b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
            position = cls.model_validate_json(raw[16:], strict=True)
        except ValueError as exc:
            raise InvalidCursor from exc
        if position.token(scope) != token:
            raise InvalidCursor
        return position


class DocumentPosition(Position):
    created_at: AwareDatetime
    id: UUID

    @property
    def key(self) -> tuple[datetime, UUID]:
        return self.created_at, self.id


class WindowPosition(Position):
    offset: int = Field(gt=0)
