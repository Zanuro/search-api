import asyncio
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation
from psycopg_pool import AsyncConnectionPool
from pydantic import SecretStr

from search_api.clients.postgres import PostgresClientRepository
from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.domain.errors import DatabaseUnavailable
from search_api.reindex import main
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


async def test_document_and_its_index_are_stored_atomically(pool):
    john = make_client()
    await PostgresClientRepository(pool).add(john)
    repository = PostgresDocumentRepository(pool)
    document = make_document(john.id)
    vector = [1.0] + [0.0] * 383

    # A rejected second vector must roll back even the document and its first chunk.
    with pytest.raises(DatabaseUnavailable):
        await repository.add(document, [("first", vector), ("second", [1.0])])
    assert await repository.get(document.id) is None

    await repository.add(document, [("first", vector), ("second", vector)])
    async with pool.connection() as conn:
        rows = await (
            await conn.execute(
                "SELECT ordinal, text, vector_dims(embedding) FROM document_chunks ORDER BY ordinal"
            )
        ).fetchall()
        assert rows == [(0, "first", 384), (1, "second", 384)]
        index = await (
            await conn.execute(
                "SELECT indexdef FROM pg_indexes WHERE tablename='document_chunks' "
                "AND indexdef LIKE '%hnsw%'"
            )
        ).fetchone()
        assert index and "vector_cosine_ops" in index[0]


async def test_reindex_backfills_existing_documents_and_replaces_their_chunks(pool, empty_database):
    john = make_client()
    await PostgresClientRepository(pool).add(john)
    repository = PostgresDocumentRepository(pool)
    doc = make_document(john.id, title="Grant", content="RSU " * 201)
    await repository.add(doc)
    settings = Settings(database_url=SecretStr(empty_database), use_fake_embeddings=True)
    for _ in range(2):
        assert await asyncio.to_thread(main, settings) == 0
        async with pool.connection() as conn:
            rows = await (
                await conn.execute(
                    "SELECT document_id, ordinal, text, vector_dims(embedding) "
                    "FROM document_chunks ORDER BY ordinal"
                )
            ).fetchall()
            assert rows == [
                (doc.id, 0, "Grant\n" + " ".join(["RSU"] * 200), 384),
                (doc.id, 1, "Grant\n" + " ".join(["RSU"] * 41), 384),
            ]


def test_reindex_reports_unreachable_database_without_credentials(capsys):
    settings = Settings(
        database_url=SecretStr("postgresql://test:secret@127.0.0.1:1/db"), database_timeout_s=0.1
    )
    assert main(settings) == 1
    message = capsys.readouterr().err
    assert "reindex failed: database" in message
    assert "secret" not in message
