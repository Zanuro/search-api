"""A failing search channel cancels the others' queries in Postgres too (D-066)."""

import asyncio
from collections.abc import Sequence
from uuid import UUID

import pytest
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.domain.errors import DatabaseUnavailable
from search_api.domain.search import DocumentCandidate, QueryExpansion
from search_api.embeddings import Vector
from search_api.embeddings.fake import FakeEmbedder
from search_api.rate_limit import RateLimiter
from search_api.rate_limit.postgres import PostgresRequestCounter
from search_api.search.postgres import PostgresClientCandidates
from search_api.search.postgres_documents import PostgresDocumentCandidates
from search_api.search.service import SearchPage, SearchService
from tests.contracts.request_counter import KEY

WAIT_S = 5.0
POLL_S = 0.01
# A pooled backend waiting for a table lock: the client query, stuck behind LOCK TABLE.
_LOCK_WAITS = "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"


class LostWhileClientsWait:
    """The keyword query loses its connection while the client query waits for a lock."""

    def __init__(self, observer: AsyncConnection) -> None:
        self._observer = observer

    def pdf_texts(self, ids):
        raise AssertionError("No PDF matches expected")

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        for _ in range(int(WAIT_S / POLL_S)):
            if await lock_waits(self._observer):
                break
            await asyncio.sleep(POLL_S)
        raise DatabaseUnavailable

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        return []


async def lock_waits(conn: AsyncConnection) -> int:
    [(count,)] = await (await conn.execute(_LOCK_WAITS)).fetchall()
    return int(count)


async def test_a_lost_channel_cancels_the_client_query_and_returns_its_connection(
    empty_database: str,
):
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    pool: AsyncConnectionPool
    async with (
        make_pool(empty_database) as pool,
        await AsyncConnection.connect(empty_database, autocommit=True) as observer,
        await AsyncConnection.connect(empty_database) as locker,
    ):
        clients = PostgresClientCandidates(pool)
        search = SearchService(clients, LostWhileClientsWait(observer), FakeEmbedder())
        async with locker.transaction():
            await locker.execute("LOCK TABLE clients IN ACCESS EXCLUSIVE MODE")
            try:
                async with asyncio.timeout(WAIT_S):
                    with pytest.raises(DatabaseUnavailable):
                        await search.search("john")
            except TimeoutError:
                pytest.fail("the search kept waiting for the client query after the outage")
            # Postgres stopped the client query; its connection went back to the pool clean.
            assert await lock_waits(observer) == 0
            stats = pool.get_stats()
            assert stats["pool_available"] == stats["pool_size"]
            assert stats.get("returns_bad", 0) == 0
        assert await clients.find("john", 10) == []  # the same pool serves the next search


async def test_a_warm_pool_serves_fifty_simultaneous_keyed_searches(empty_database: str):
    # D-051 sized a process's pool for 50 requests in flight. Each request spends its rate limit
    # first and returns that connection; its search then holds up to three at once (D-066).
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        await open_every_connection(pool)
        limiter = RateLimiter(
            PostgresRequestCounter(pool), reads_per_minute=1000, writes_per_minute=1
        )
        search = SearchService(
            PostgresClientCandidates(pool), PostgresDocumentCandidates(pool), FakeEmbedder()
        )

        async def keyed_search(query: str) -> SearchPage:
            await limiter.spend(KEY, "GET")
            return await search.search(query)

        queries = [f"client {n}" for n in range(50)]
        pages = await asyncio.gather(*(keyed_search(q) for q in queries), return_exceptions=True)

    assert [type(page).__name__ for page in pages] == ["SearchPage"] * 50


async def open_every_connection(pool: AsyncConnectionPool) -> None:
    """A pool opens with one connection and grows one at a time: warm it up to its maximum."""
    all_open = asyncio.Barrier(pool.max_size)

    async def hold() -> None:
        async with pool.connection():
            await all_open.wait()

    await asyncio.gather(*(hold() for _ in range(pool.max_size)))
