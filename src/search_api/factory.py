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
from search_api.documents.service import DocumentService
from search_api.search.in_memory import InMemoryClientCandidates
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from search_api.search.postgres import PostgresClientCandidates
from search_api.search.postgres_documents import PostgresDocumentCandidates
from search_api.search.service import SearchService
from search_api.web.app import Lifespan, create_app


def build_app(settings: Settings) -> FastAPI:
    if settings.use_fakes:
        client_repository = InMemoryClientRepository()
        document_repository = InMemoryDocumentRepository(client_repository)
        client_service = ClientService(client_repository)
        return create_app(
            client_service,
            DocumentService(document_repository, client_service),
            SearchService(
                InMemoryClientCandidates(client_repository),
                InMemoryDocumentCandidates(document_repository),
            ),
            InMemoryDatabaseProbe(),
        )
    pool = make_pool(settings.database_url.get_secret_value(), settings.database_timeout_s)
    client_service = ClientService(PostgresClientRepository(pool))
    return create_app(
        client_service,
        DocumentService(PostgresDocumentRepository(pool), client_service),
        SearchService(PostgresClientCandidates(pool), PostgresDocumentCandidates(pool)),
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
