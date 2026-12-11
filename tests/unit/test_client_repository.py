import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from tests.contracts.client_repository import ClientRepositoryContract


class TestInMemoryClientRepository(ClientRepositoryContract):
    @pytest.fixture
    def repository(self) -> InMemoryClientRepository:
        return InMemoryClientRepository()
