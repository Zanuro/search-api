"""Behaviour every RequestCounter adapter must share (D-069).

Subclass in each lane and provide a `counter` fixture: the in-memory Fake in `tests/unit`, the
Postgres adapter in `tests/db`.
"""

from datetime import UTC, datetime, timedelta

from search_api.rate_limit import RequestCounter

MINUTE = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
KEY = "a" * 64  # A SHA-256 hex fingerprint, as RequestGuard leaves it.
OTHER_KEY = "b" * 64


class RequestCounterContract:
    async def test_each_hit_returns_the_window_total(self, counter: RequestCounter):
        assert [await counter.hit(KEY, "read", MINUTE) for _ in range(3)] == [1, 2, 3]

    async def test_keys_and_buckets_count_separately(self, counter: RequestCounter):
        await counter.hit(KEY, "read", MINUTE)

        assert await counter.hit(OTHER_KEY, "read", MINUTE) == 1
        assert await counter.hit(KEY, "write", MINUTE) == 1
        assert await counter.hit(KEY, "read", MINUTE) == 2

    async def test_a_new_window_starts_from_one(self, counter: RequestCounter):
        await counter.hit(KEY, "read", MINUTE)

        assert await counter.hit(KEY, "read", MINUTE + timedelta(minutes=1)) == 1
