from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation
from psycopg_pool import AsyncConnectionPool

from search_api.clients.postgres import PostgresClientRepository
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.domain.errors import DatabaseUnavailable
from tests.contracts.client_repository import make_client
from tests.contracts.document_repository import DocumentRepositoryContract, make_document


@pytest.fixture
async def pool(empty_database: str) -> AsyncIterator[AsyncConnectionPool]:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        yield pool


class TestPostgresDocumentRepository(DocumentRepositoryContract):
    @pytest.fixture
    def clients(self, pool: AsyncConnectionPool) -> PostgresClientRepository:
        return PostgresClientRepository(pool)

    @pytest.fixture
    def repository(self, pool: AsyncConnectionPool) -> PostgresDocumentRepository:
        return PostgresDocumentRepository(pool)


async def test_deleting_a_client_deletes_its_documents(pool, empty_database):
    john = make_client()
    await PostgresClientRepository(pool).add(john)
    repository = PostgresDocumentRepository(pool)
    document = make_document(john.id)
    await repository.add(document)

    # No delete endpoint yet (out of scope); the FK's ON DELETE CASCADE is checked in SQL.
    async with await AsyncConnection.connect(empty_database, autocommit=True) as conn:
        await conn.execute("DELETE FROM clients WHERE id = %s", (john.id,))

    assert await repository.get(document.id) is None


async def test_a_duplicate_document_id_is_not_reported_as_a_missing_client(pool):
    john = make_client()
    await PostgresClientRepository(pool).add(john)
    repository = PostgresDocumentRepository(pool)
    document = make_document(john.id)
    await repository.add(document)

    # Same primary key: a bug, not a client error → must not become a 404.
    with pytest.raises(UniqueViolation):
        await repository.add(make_document(john.id, id=document.id))


async def test_unreachable_database_raises_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        repository = PostgresDocumentRepository(pool)
        with pytest.raises(DatabaseUnavailable):
            await repository.list_for_client(uuid4())
