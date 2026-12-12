import asyncio
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from psycopg.errors import DataException, UniqueViolation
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


async def test_client_delete_cascades_through_chunks_and_preserves_other_owner(pool):
    clients = PostgresClientRepository(pool)
    docs = PostgresDocumentRepository(pool)
    john, jane = make_client(), make_client(email="jane@example.org")
    for owner in (john, jane):
        await clients.add(owner)
    kept = make_document(jane.id)
    for row in (make_document(john.id), make_document(john.id), kept):
        await docs.add(row, [("first", [1.0] * 384), ("second", [1.0] * 384)])
    assert await clients.delete(john.id)
    assert not await clients.delete(john.id)
    assert await clients.get(john.id) is None
    assert await docs.list_for_client(john.id) == []
    assert await docs.get(kept.id) == kept
    async with pool.connection() as conn:
        rows = await (await conn.execute("SELECT document_id FROM document_chunks")).fetchall()
        assert rows == [(kept.id,), (kept.id,)]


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
        with pytest.raises(DatabaseUnavailable):
            await repository.add(make_document(uuid4()), [("first", [1.0] + [0.0] * 383)])


async def test_document_and_its_index_are_stored_atomically(pool):
    john = make_client()
    await PostgresClientRepository(pool).add(john)
    repository = PostgresDocumentRepository(pool)
    document = make_document(john.id)
    vector = [1.0] + [0.0] * 383

    # A rejected second vector is a data bug (500, D-058, not a retryable 503), and it must
    # roll back even the document and its first chunk.
    with pytest.raises(DataException):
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


async def test_delete_document_removes_only_its_chunks_and_has_one_winner(pool):
    client = make_client()
    await PostgresClientRepository(pool).add(client)
    repo = PostgresDocumentRepository(pool)
    doc, sibling = make_document(client.id), make_document(client.id)
    for row in (doc, sibling):
        await repo.add(row, [("passage", [1.0] * 384)])
    results = await asyncio.gather(repo.delete(doc.id), repo.delete(doc.id))
    assert sorted(results) == [False, True]
    assert await repo.get(doc.id) is None
    assert await repo.get(sibling.id) == sibling
    async with pool.connection() as conn:
        assert await (await conn.execute("SELECT document_id FROM document_chunks")).fetchall() == [
            (sibling.id,)
        ]


async def test_count_covers_every_client_and_drops_on_delete(pool):
    """The document cap (D-070) counts the whole store, not one client's documents."""
    clients, docs = PostgresClientRepository(pool), PostgresDocumentRepository(pool)
    john, maria = make_client(), make_client(email="maria@example.com")
    for owner in (john, maria):
        await clients.add(owner)
    first, second = make_document(john.id), make_document(maria.id)
    assert await docs.count() == 0

    for document in (first, second):
        await docs.add(document)
    assert await docs.count() == 2

    await docs.delete(first.id)
    assert await docs.count() == 1
