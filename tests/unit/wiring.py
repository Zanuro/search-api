"""Builds the app over in-memory adapters, with one Fake swapped in where a test needs it."""

from fastapi import FastAPI
from pydantic import SecretStr

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.clients.repository import ClientRepository
from search_api.clients.service import ClientService
from search_api.db.health import DatabaseProbe, InMemoryDatabaseProbe
from search_api.documents.repository import DocumentRepository
from search_api.documents.service import DocumentService
from search_api.embeddings import Embedder
from search_api.embeddings.fake import FakeEmbedder
from search_api.rate_limit import RateLimiter
from search_api.search.candidates import ClientCandidateRepository, DocumentCandidateRepository
from search_api.search.in_memory import InMemoryClientCandidates
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from search_api.search.service import SearchService
from search_api.summaries import Summarizer
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.web.app import create_app


def make_app(
    client_repository: ClientRepository | None = None,
    document_repository: DocumentRepository | None = None,
    database_probe: DatabaseProbe | None = None,
    client_candidates: ClientCandidateRepository | None = None,
    embedder: Embedder | None = None,
    document_candidates: DocumentCandidateRepository | None = None,
    summarizer: Summarizer | None = None,
    api_keys: tuple[SecretStr, ...] = (),
    rate_limiter: RateLimiter | None = None,
    max_documents: int = 500,
) -> FastAPI:
    in_memory_clients = InMemoryClientRepository()
    clients = client_repository or in_memory_clients
    in_memory_documents = in_memory_clients.documents
    client_service = ClientService(clients)
    documents = document_repository or in_memory_documents
    embedder = embedder or FakeEmbedder()
    return create_app(
        client_service,
        DocumentService(
            documents,
            client_service,
            embedder,
            summarizer or ExtractiveSummarizer(),
            max_documents=max_documents,
        ),
        SearchService(
            client_candidates or InMemoryClientCandidates(in_memory_clients),
            document_candidates or InMemoryDocumentCandidates(in_memory_documents),
            embedder,
        ),
        database_probe or InMemoryDatabaseProbe(),
        api_keys=api_keys,
        rate_limiter=rate_limiter,
    )
