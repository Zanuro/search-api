from collections.abc import AsyncIterator

import pytest
from psycopg.errors import UniqueViolation

from search_api.clients.postgres import PostgresClientRepository
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.domain.errors import DatabaseUnavailable
from tests.contracts.client_repository import ClientRepositoryContract, make_client


class TestPostgresClientRepository(ClientRepositoryContract):
    @pytest.fixture
    async def repository(self, empty_database: str) -> AsyncIterator[PostgresClientRepository]:
        await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
        async with make_pool(empty_database) as pool:
            yield PostgresClientRepository(pool)


async def test_a_null_description_stored_before_d068_reads_back_as_an_empty_string(
    empty_database,
):
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        repository = PostgresClientRepository(pool)
        client = make_client()
        await repository.add(client)
        async with pool.connection() as conn:
            await conn.execute("UPDATE clients SET description = NULL WHERE id = %s", (client.id,))

        stored = await repository.get(client.id)

    assert stored is not None
    assert stored.description == ""


async def test_unreachable_database_raises_database_unavailable():
    # Port 1 on localhost refuses connections: the pool times out waiting for one.
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        repository = PostgresClientRepository(pool)
        with pytest.raises(DatabaseUnavailable):
            await repository.add(make_client())


async def test_a_unique_violation_other_than_email_is_not_reported_as_duplicate_email(
    empty_database,
):
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        repository = PostgresClientRepository(pool)
        client = make_client()
        await repository.add(client)

        # Same primary key, different email: a bug, not a client error → must not become a 409.
        with pytest.raises(UniqueViolation):
            await repository.add(make_client(id=client.id, email="other@neviswealth.com"))
