"""Builds the app over in-memory adapters, with one Fake swapped in where a test needs it."""

from fastapi import FastAPI

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.clients.repository import ClientRepository
from search_api.clients.service import ClientService
from search_api.db.health import DatabaseProbe, InMemoryDatabaseProbe
from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.documents.repository import DocumentRepository
from search_api.documents.service import DocumentService
from search_api.web.app import create_app


def make_app(
    client_repository: ClientRepository | None = None,
    document_repository: DocumentRepository | None = None,
    database_probe: DatabaseProbe | None = None,
) -> FastAPI:
    clients = client_repository or InMemoryClientRepository()
    client_service = ClientService(clients)
    documents = document_repository or InMemoryDocumentRepository(clients)
    return create_app(
        client_service,
        DocumentService(documents, client_service),
        database_probe or InMemoryDatabaseProbe(),
    )
