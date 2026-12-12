"""Per-key request budgets in fixed windows (D-069). Counts go through the `RequestCounter` port."""

import math
from collections.abc import Callable
from dataclasses import dataclass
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


@dataclass(frozen=True)
class Budget:
    requests: int
    window: timedelta


def window_start(now: datetime, window: timedelta) -> datetime:
    """The start of the fixed window holding `now`. Windows align to the Unix epoch, so every
    app instance computes the same one."""
    seconds = int(window.total_seconds())
    return datetime.fromtimestamp(int(now.timestamp()) // seconds * seconds, UTC)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class RateLimiter:
    def __init__(
        self,
        counter: RequestCounter,
        reads_per_minute: int,
        writes_per_hour: int,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._counter = counter
        self._budgets: dict[Bucket, Budget] = {
            "read": Budget(reads_per_minute, timedelta(minutes=1)),
            "write": Budget(writes_per_hour, timedelta(hours=1)),
        }
        self._clock = clock

    async def spend(self, key: str, method: str) -> None:
        """Count one request for `key`. Raise RateLimited once the window's budget is spent."""
        bucket: Bucket = "read" if method in READ_METHODS else "write"
        budget = self._budgets[bucket]
        now = self._clock()
        start = window_start(now, budget.window)
        if await self._counter.hit(key, bucket, start) > budget.requests:
            raise RateLimited(bucket, math.ceil((start + budget.window - now).total_seconds()))
