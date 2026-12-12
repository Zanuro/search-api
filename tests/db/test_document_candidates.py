from collections.abc import AsyncIterator
from uuid import UUID

import psycopg
import pytest
from psycopg_pool import AsyncConnectionPool

from search_api.clients.postgres import PostgresClientRepository
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.domain.errors import DatabaseUnavailable
from search_api.search.postgres_documents import PostgresDocumentCandidates
from tests.contracts.client_repository import make_client
from tests.contracts.document_candidates import DocumentExpansionContract
from tests.contracts.document_repository import make_document


@pytest.fixture
async def pool(empty_database: str) -> AsyncIterator[AsyncConnectionPool]:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        yield pool


class TestPostgresDocumentCandidates(DocumentExpansionContract):
    @pytest.fixture
    def clients(self, pool: AsyncConnectionPool) -> PostgresClientRepository:
        return PostgresClientRepository(pool)

    @pytest.fixture
    def documents(self, pool: AsyncConnectionPool) -> PostgresDocumentRepository:
        return PostgresDocumentRepository(pool)

    @pytest.fixture
    def candidates(self, pool: AsyncConnectionPool) -> PostgresDocumentCandidates:
        return PostgresDocumentCandidates(pool)


@pytest.fixture
async def owner(pool: AsyncConnectionPool) -> UUID:
    client = make_client()
    await PostgresClientRepository(pool).add(client)
    return client.id


async def test_words_are_stemmed_and_stop_words_ignored(pool, owner):
    # Postgres only: the in-memory Fake matches words exactly.
    documents = PostgresDocumentRepository(pool)
    await documents.add(make_document(owner, title="Cap table", content="Shares held."))
    candidates = PostgresDocumentCandidates(pool)

    for query in ("cap tables", "the cap table", "sharing"):
        [found] = await candidates.find(query, limit=10)
        assert found.document.title == "Cap table", query
    assert await candidates.find("the of and", limit=10) == []


async def test_highlight_marks_accented_words_as_written(pool, owner):
    content = "Annual tax return of María García, Madrid."
    await PostgresDocumentRepository(pool).add(make_document(owner, content=content))

    [found] = await PostgresDocumentCandidates(pool).find("maria garcia", limit=10)

    assert "<mark>María</mark> <mark>García</mark>" in found.highlight


async def test_unreachable_database_raises_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresDocumentCandidates(pool).find("cap table", limit=10)


async def test_unreachable_database_raises_database_unavailable_for_semantic_search():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresDocumentCandidates(pool).nearest([1.0] + [0.0] * 383, limit=1)


# A schema or SQL error is a bug, not an outage: it must reach the 500 handler unchanged
# instead of a retryable 503 (D-058).
async def test_missing_chunk_index_is_a_database_bug_not_unavailable(pool):
    async with pool.connection() as conn:
        await conn.execute("DROP TABLE document_chunks")
    with pytest.raises(psycopg.errors.UndefinedTable):
        await PostgresDocumentCandidates(pool).nearest([1.0] + [0.0] * 383, limit=1)


async def test_missing_tag_index_column_is_a_database_bug_not_unavailable(pool):
    async with pool.connection() as conn:
        await conn.execute("ALTER TABLE documents DROP COLUMN search_tsv")
    with pytest.raises(psycopg.errors.UndefinedColumn):
        await PostgresDocumentCandidates(pool).find("residency", limit=1)
