"""Per-key request budgets in fixed windows (D-069). Counts go through the `RequestCounter` port."""

import math
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

type Bucket = Literal["read", "write"]
READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})  # Every other method spends a write.


class RequestCounter(Protocol):
    async def hit(self, key: str, bucket: Bucket, window_start: datetime) -> int:
        """Count one request in this window atomically and return the window's total so far.

        Drops the key's older windows for the same bucket, so storage stays bounded.
        Raises DatabaseUnavailable when the store cannot be reached.
        """
        ...


class RateLimited(Exception):
    """The key has spent its budget for the current window (maps to 429)."""

    def __init__(self, bucket: Bucket, retry_after_s: int) -> None:
        super().__init__(bucket)
        self.bucket: Bucket = bucket
        self.retry_after_s = retry_after_s


def _utc_now() -> datetime:
    return datetime.now(UTC)


class RateLimiter:
    def __init__(
        self,
        counter: RequestCounter,
        reads_per_minute: int,
        writes_per_minute: int,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._counter = counter
        self._budgets: dict[Bucket, int] = {
            "read": reads_per_minute,
            "write": writes_per_minute,
        }
        self._clock = clock

    async def spend(self, key: str, method: str) -> None:
        """Count one request for `key`. Raise RateLimited once the window's budget is spent."""
        bucket: Bucket = "read" if method in READ_METHODS else "write"
        now = self._clock()
        start = now.replace(second=0, microsecond=0)
        if await self._counter.hit(key, bucket, start) > self._budgets[bucket]:
            remaining = start + timedelta(minutes=1) - now
            raise RateLimited(bucket, math.ceil(remaining.total_seconds()))
