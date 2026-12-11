"""In-memory client repository: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`."""

from uuid import UUID

from search_api.domain.clients import Client


class InMemoryClientRepository:
    def __init__(self) -> None:
        self._clients: dict[UUID, Client] = {}

    async def add(self, client: Client) -> None:
        self._clients[client.id] = client

    async def get(self, client_id: UUID) -> Client | None:
        return self._clients.get(client_id)
