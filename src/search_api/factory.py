"""Composition root: builds the app and its adapters from Settings.

The only place that chooses between real and Fake adapters (`SEARCH_API_USE_FAKES`).
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.clients.postgres import PostgresClientRepository
from search_api.clients.service import ClientService
from search_api.config import Settings
from search_api.db.health import InMemoryDatabaseProbe, PostgresDatabaseProbe
from search_api.db.pool import make_pool
from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.documents.service import DocumentService, reindex
from search_api.embeddings import Embedder
from search_api.embeddings.fake import FakeEmbedder
from search_api.embeddings.fastembed import FastEmbedder
from search_api.search.in_memory import InMemoryClientCandidates
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from search_api.search.postgres import PostgresClientCandidates
from search_api.search.postgres_documents import PostgresDocumentCandidates
from search_api.search.service import SearchService
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.web.app import Lifespan, create_app


def make_embedder(settings: Settings) -> Embedder:
    if settings.use_fakes or settings.use_fake_embeddings:
        return FakeEmbedder()
    return FastEmbedder()


def build_app(settings: Settings) -> FastAPI:
    embedder = make_embedder(settings)
    summarizer = ExtractiveSummarizer()
    if settings.use_fakes:
        client_repository = InMemoryClientRepository()
        document_repository = InMemoryDocumentRepository(client_repository)
        client_service = ClientService(client_repository)
        return create_app(
            client_service,
            DocumentService(document_repository, client_service, embedder, summarizer),
            SearchService(
                InMemoryClientCandidates(client_repository),
                InMemoryDocumentCandidates(document_repository),
                embedder,
            ),
            InMemoryDatabaseProbe(),
        )
    pool = make_pool(settings.database_url.get_secret_value(), settings.database_timeout_s)
    client_service = ClientService(PostgresClientRepository(pool))
    return create_app(
        client_service,
        DocumentService(PostgresDocumentRepository(pool), client_service, embedder, summarizer),
        SearchService(PostgresClientCandidates(pool), PostgresDocumentCandidates(pool), embedder),
        PostgresDatabaseProbe(pool),
        lifespan=_pool_lifespan(pool),
    )


def create_app_from_env() -> FastAPI:
    """Uvicorn entry point: `uvicorn search_api.factory:create_app_from_env --factory`."""
    return build_app(Settings())


def _pool_lifespan(pool: AsyncConnectionPool) -> Lifespan:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        async with pool:
            yield

    return lifespan


async def rebuild_index(settings: Settings) -> int:
    """Reindex the configured Postgres database with the same model as the API."""
    pool = make_pool(settings.database_url.get_secret_value(), settings.database_timeout_s)
    async with pool:
        return await reindex(PostgresDocumentRepository(pool), make_embedder(settings))
