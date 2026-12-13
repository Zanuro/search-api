"""Composition root: builds the app and its adapters from Settings.

The only place that chooses between real and Fake adapters (`SEARCH_API_USE_FAKES`).
"""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from functools import partial
from pathlib import Path

import httpx
from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.clients.postgres import PostgresClientRepository
from search_api.clients.service import ClientService
from search_api.config import Settings, load_settings
from search_api.db.health import InMemoryDatabaseProbe, PostgresDatabaseProbe
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.documents.service import DocumentService, reindex
from search_api.embeddings import Embedder
from search_api.embeddings.fake import FakeEmbedder
from search_api.embeddings.fastembed import FastEmbedder, ModelLoader, load_model
from search_api.rate_limit import RateLimiter, RequestCounter
from search_api.rate_limit.in_memory import InMemoryRequestCounter
from search_api.rate_limit.postgres import PostgresRequestCounter
from search_api.search.in_memory import InMemoryClientCandidates
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from search_api.search.postgres import PostgresClientCandidates
from search_api.search.postgres_documents import PostgresDocumentCandidates
from search_api.search.service import SearchService
from search_api.summaries import Summarizer
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.summaries.fallback import FallbackSummarizer
from search_api.summaries.groq import GroqSummarizer
from search_api.summaries.ollama import OllamaSummarizer
from search_api.uploads.jobs import Worker
from search_api.uploads.postgres import PostgresUploads
from search_api.web.app import Lifespan, create_app


def make_embedder(
    settings: Settings, *, model_dir: Path | None = None, load: ModelLoader = load_model
) -> Embedder:
    if settings.use_fakes or settings.use_fake_embeddings:
        return FakeEmbedder()
    return FastEmbedder(
        partial(load, model_dir, threads=settings.embedding_threads),
        query_cache_size=settings.query_cache_size,
    )


def make_summarizer(settings: Settings, http: httpx.AsyncClient | None) -> Summarizer:
    fallback = ExtractiveSummarizer()
    if http is None:
        return fallback
    primary: Summarizer
    if settings.local_qwen:
        primary = OllamaSummarizer(
            http, host=settings.ollama_host, max_input_chars=settings.summary_max_input_chars
        )
    else:
        primary = GroqSummarizer(
            http, settings.groq_api_key, settings.summary_model, settings.summary_max_input_chars
        )
    return FallbackSummarizer(primary, fallback, settings.generation_timeout_s)


def make_rate_limiter(settings: Settings, counter: RequestCounter) -> RateLimiter:
    return RateLimiter(counter, settings.reads_per_minute, settings.writes_per_minute)


def build_app(
    settings: Settings, *, model_dir: Path | None = None, local_recovery: bool = False
) -> FastAPI:
    embedder = make_embedder(settings, model_dir=model_dir)
    if settings.use_fakes:
        client_repository = InMemoryClientRepository()
        document_repository = client_repository.documents
        client_service = ClientService(client_repository)
        return create_app(
            client_service,
            DocumentService(
                document_repository,
                client_service,
                embedder,
                ExtractiveSummarizer(),
                max_documents=settings.max_documents,
            ),
            SearchService(
                InMemoryClientCandidates(client_repository),
                InMemoryDocumentCandidates(document_repository),
                embedder,
            ),
            InMemoryDatabaseProbe(),
            worker=Worker(document_repository.uploads, embedder, ExtractiveSummarizer()),
            cron_secret=settings.cron_secret,
            api_keys=settings.api_keys,
            rate_limiter=make_rate_limiter(settings, InMemoryRequestCounter()),
        )
    pool = make_pool(settings.database_url.get_secret_value(), settings.database_timeout_s)
    client_service = ClientService(PostgresClientRepository(pool))
    http = (
        httpx.AsyncClient(timeout=settings.generation_timeout_s, trust_env=not settings.local_qwen)
        if settings.local_qwen or settings.groq_api_key
        else None
    )
    summarizer = make_summarizer(settings, http)
    worker = Worker(PostgresUploads(pool), embedder, summarizer)
    return create_app(
        client_service,
        DocumentService(
            PostgresDocumentRepository(pool),
            client_service,
            embedder,
            summarizer,
            max_documents=settings.max_documents,
        ),
        SearchService(PostgresClientCandidates(pool), PostgresDocumentCandidates(pool), embedder),
        PostgresDatabaseProbe(pool),
        lifespan=_lifespan(pool, http, worker if local_recovery else None),
        worker=worker,
        cron_secret=settings.cron_secret,
        api_keys=settings.api_keys,
        rate_limiter=make_rate_limiter(settings, PostgresRequestCounter(pool)),
    )


def create_app_from_env() -> FastAPI:
    """Uvicorn entry point: `uvicorn search_api.factory:create_app_from_env --factory`."""
    return build_app(load_settings(), local_recovery=True)


def _lifespan(
    pool: AsyncConnectionPool, http: httpx.AsyncClient | None, worker: Worker | None
) -> Lifespan:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(pool)
            if http:
                await stack.enter_async_context(http)
            task = asyncio.create_task(worker.maintain()) if worker else None
            try:
                yield
            finally:
                if task:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task

    return lifespan


async def rebuild_index(settings: Settings) -> int:
    """Reindex the configured Postgres database with the same model as the API."""
    pool = make_pool(settings.database_url.get_secret_value(), settings.database_timeout_s)
    async with pool:
        return await reindex(PostgresDocumentRepository(pool), make_embedder(settings))
