"""Fixed windows: which budget a request spends, when it is refused, when to retry (D-069)."""

from datetime import UTC, datetime, timedelta

import pytest

from search_api.rate_limit import RateLimited, RateLimiter
from search_api.rate_limit.in_memory import InMemoryRequestCounter
from tests.contracts.request_counter import RequestCounterContract

T0 = datetime(2026, 12, 12, 10, 0, 0, tzinfo=UTC)


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class TestInMemoryRequestCounter(RequestCounterContract):
    @pytest.fixture
    def counter(self) -> InMemoryRequestCounter:
        return InMemoryRequestCounter()


def _limiter(clock: Clock, counter: InMemoryRequestCounter | None = None) -> RateLimiter:
    return RateLimiter(counter or InMemoryRequestCounter(), 2, 1, clock=clock)


async def test_both_budgets_align_to_the_same_clock_minute():
    counter = InMemoryRequestCounter()
    clock = Clock(T0 + timedelta(minutes=7, seconds=42, microseconds=5))
    limiter = _limiter(clock, counter)
    await limiter.spend("key", "GET")
    await limiter.spend("key", "POST")
    start = T0 + timedelta(minutes=7)
    assert counter.windows() == [("key", "read", start), ("key", "write", start)]


async def test_the_request_after_the_budget_is_refused_until_the_window_ends():
    clock = Clock(T0 + timedelta(seconds=20, milliseconds=300))
    limiter = _limiter(clock)
    await limiter.spend("key", "GET")
    await limiter.spend("key", "HEAD")

    with pytest.raises(RateLimited) as refused:
        await limiter.spend("key", "GET")

    assert (refused.value.bucket, refused.value.retry_after_s) == ("read", 40)


async def test_a_new_window_restores_the_budget():
    clock = Clock(T0 + timedelta(seconds=59))
    limiter = _limiter(clock)
    for _ in range(2):
        await limiter.spend("key", "GET")

    clock.now = T0 + timedelta(minutes=1)
    await limiter.spend("key", "GET")


@pytest.mark.parametrize("method", ["POST", "DELETE", "PUT", "PATCH"])
async def test_every_other_method_spends_the_minute_write_budget(method):
    clock = Clock(T0 + timedelta(minutes=7, seconds=59, milliseconds=1))
    limiter = _limiter(clock)
    await limiter.spend("key", method)

    with pytest.raises(RateLimited) as refused:
        await limiter.spend("key", "POST")

    assert (refused.value.bucket, refused.value.retry_after_s) == ("write", 1)
    clock.now = T0 + timedelta(minutes=8)
    await limiter.spend("key", "POST")


async def test_only_the_current_window_is_kept_per_key_and_bucket():
    counter = InMemoryRequestCounter()
    clock = Clock(T0)
    limiter = _limiter(clock, counter)
    await limiter.spend("key", "GET")
    await limiter.spend("other", "GET")

    clock.now = T0 + timedelta(minutes=5)
    await limiter.spend("key", "GET")

    assert counter.windows() == [
        ("key", "read", T0 + timedelta(minutes=5)),
        ("other", "read", T0),
    ]
