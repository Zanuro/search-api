import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.search.in_memory import InMemoryClientCandidates
from tests.contracts.client_candidates import ClientCandidateRepositoryContract


class TestInMemoryClientCandidates(ClientCandidateRepositoryContract):
    @pytest.fixture
    def clients(self) -> InMemoryClientRepository:
        return InMemoryClientRepository()

    @pytest.fixture
    def candidates(self, clients: InMemoryClientRepository) -> InMemoryClientCandidates:
        return InMemoryClientCandidates(clients)
