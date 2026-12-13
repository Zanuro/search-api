"""Per-key budgets in Postgres: shared by every app instance, bounded, and fail closed (D-069)."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta

import httpx
import pytest
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.domain.errors import DatabaseUnavailable
from search_api.factory import build_app
from search_api.rate_limit.postgres import PostgresRequestCounter
from tests.contracts.request_counter import KEY, MINUTE, OTHER_KEY, RequestCounterContract

ADA = {"first_name": "Ada", "last_name": "Lee", "email": "ada@example.com"}


@pytest.fixture
async def migrated(empty_database: str) -> str:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    return empty_database


@pytest.fixture
async def pool(migrated: str) -> AsyncIterator[AsyncConnectionPool]:
    async with make_pool(migrated) as pool:
        yield pool


class TestPostgresRequestCounter(RequestCounterContract):
    @pytest.fixture
    def counter(self, pool: AsyncConnectionPool) -> PostgresRequestCounter:
        return PostgresRequestCounter(pool)


async def _windows(url: str) -> list[tuple[str, str, int]]:
    async with await AsyncConnection.connect(url) as conn:
        rows = await conn.execute(
            "SELECT key_fingerprint, bucket, hits FROM rate_limit_windows ORDER BY 1, 2"
        )
        return await rows.fetchall()


async def test_two_pools_share_one_count_without_losing_concurrent_hits(migrated):
    async with make_pool(migrated) as first, make_pool(migrated) as second:
        counters = [PostgresRequestCounter(first), PostgresRequestCounter(second)]
        totals = await asyncio.gather(
            *(counters[i % 2].hit(KEY, "read", MINUTE) for i in range(20))
        )

    assert sorted(totals) == list(range(1, 21))  # One atomic upsert each: no lost update.


async def test_a_new_window_drops_the_keys_older_window_for_that_bucket(pool, migrated):
    counter = PostgresRequestCounter(pool)
    await counter.hit(KEY, "read", MINUTE)
    await counter.hit(KEY, "write", MINUTE)
    await counter.hit(OTHER_KEY, "read", MINUTE)

    await counter.hit(KEY, "read", MINUTE + timedelta(minutes=3))

    assert await _windows(migrated) == [(KEY, "read", 1), (KEY, "write", 1), (OTHER_KEY, "read", 1)]
    async with await AsyncConnection.connect(migrated) as conn:
        starts = await conn.execute(
            "SELECT window_start FROM rate_limit_windows WHERE key_fingerprint = %s"
            " AND bucket = 'read'",
            (KEY,),
        )
        assert await starts.fetchall() == [(MINUTE + timedelta(minutes=3),)]


async def test_an_unreachable_database_is_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresRequestCounter(pool).hit(KEY, "read", MINUTE)


def _keyed_app(url: str, writes_per_minute: int):
    keys = (SecretStr("first-example"),)
    settings = Settings(
        database_url=SecretStr(url), api_keys=keys, writes_per_minute=writes_per_minute
    )
    return build_app(settings)


async def test_a_second_app_instance_sees_the_writes_the_first_one_counted(migrated):
    first, second = (
        _keyed_app(migrated, writes_per_minute=1),
        _keyed_app(migrated, writes_per_minute=1),
    )
    async with (
        first.router.lifespan_context(first),
        second.router.lifespan_context(second),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=first), base_url="http://a") as one,
        httpx.AsyncClient(transport=httpx.ASGITransport(app=second), base_url="http://b") as two,
    ):
        headers = {"X-API-Key": "first-example"}
        assert (await one.post("/clients", json=ADA, headers=headers)).status_code == 201
        refused = await two.post(
            "/clients", json=ADA | {"email": "ada2@example.com"}, headers=headers
        )

    assert refused.status_code == 429
    assert 1 <= int(refused.headers["Retry-After"]) <= 60
    assert [bucket for _, bucket, _ in await _windows(migrated)] == ["write"]
