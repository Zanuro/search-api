"""In-memory client repository: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`."""

from uuid import UUID

from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.domain.clients import Client
from search_api.domain.errors import DuplicateEmail


class InMemoryClientRepository:
    def __init__(self) -> None:
        self._clients: dict[UUID, Client] = {}
        self.documents = InMemoryDocumentRepository(self)

    async def add(self, client: Client) -> None:
        """Raises DuplicateEmail like the Postgres unique index on `lower(email)`."""
        email = client.email.lower()
        if any(existing.email.lower() == email for existing in self._clients.values()):
            raise DuplicateEmail
        self._clients[client.id] = client

    async def get(self, client_id: UUID) -> Client | None:
        return self._clients.get(client_id)

    async def delete(self, client_id: UUID) -> bool:
        if self._clients.pop(client_id, None) is None:
            return False
        self.documents.delete_for_client(client_id)
        return True

    def list_all(self) -> list[Client]:
        """Every stored client (Fake-only: the in-memory search adapter scans them)."""
        return list(self._clients.values())
