"""Stateless continuations. Checksums bind scope and detect mistakes, never grant access."""

from base64 import b64decode, urlsafe_b64encode
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from search_api.domain.search import ClientCandidate
from search_api.search.matching import TIER_ORDER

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


class ClientPosition(DocumentPosition):
    priority: int = Field(ge=1, le=4)
    similarity: float = Field(ge=0, le=1)

    @classmethod
    def from_candidate(cls, candidate: ClientCandidate) -> "ClientPosition":
        return cls(
            priority=len(TIER_ORDER) - TIER_ORDER.index(candidate.tier),
            similarity=candidate.similarity if candidate.tier == "fuzzy" else 0,
            created_at=candidate.client.created_at,
            id=candidate.client.id,
        )

    @property
    def rank_key(self) -> tuple[int, float, datetime, UUID]:
        return self.priority, self.similarity, self.created_at, self.id


class WindowPosition(Position):
    offset: int = Field(gt=0)
