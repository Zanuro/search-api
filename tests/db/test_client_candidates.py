from collections.abc import AsyncIterator

import pytest
from psycopg_pool import AsyncConnectionPool

from search_api.clients.postgres import PostgresClientRepository
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.domain.errors import DatabaseUnavailable
from search_api.search.postgres import PostgresClientCandidates
from tests.contracts.client_candidates import ClientCandidateRepositoryContract


@pytest.fixture
async def pool(empty_database: str) -> AsyncIterator[AsyncConnectionPool]:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        yield pool


class TestPostgresClientCandidates(ClientCandidateRepositoryContract):
    @pytest.fixture
    def clients(self, pool: AsyncConnectionPool) -> PostgresClientRepository:
        return PostgresClientRepository(pool)

    @pytest.fixture
    def candidates(self, pool: AsyncConnectionPool) -> PostgresClientCandidates:
        return PostgresClientCandidates(pool)


async def test_unreachable_database_raises_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresClientCandidates(pool).find("NevisWealth", limit=10)
