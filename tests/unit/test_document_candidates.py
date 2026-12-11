import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from tests.contracts.document_candidates import DocumentCandidateRepositoryContract


class TestInMemoryDocumentCandidates(DocumentCandidateRepositoryContract):
    @pytest.fixture
    def clients(self) -> InMemoryClientRepository:
        return InMemoryClientRepository()

    @pytest.fixture
    def documents(self, clients: InMemoryClientRepository) -> InMemoryDocumentRepository:
        return InMemoryDocumentRepository(clients)

    @pytest.fixture
    def candidates(self, documents: InMemoryDocumentRepository) -> InMemoryDocumentCandidates:
        return InMemoryDocumentCandidates(documents)
