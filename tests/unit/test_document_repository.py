import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.documents.in_memory import InMemoryDocumentRepository
from tests.contracts.document_repository import DocumentRepositoryContract


class TestInMemoryDocumentRepository(DocumentRepositoryContract):
    @pytest.fixture
    def clients(self) -> InMemoryClientRepository:
        return InMemoryClientRepository()

    @pytest.fixture
    def repository(self, clients: InMemoryClientRepository) -> InMemoryDocumentRepository:
        return InMemoryDocumentRepository(clients)
