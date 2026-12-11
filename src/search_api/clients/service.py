"""Client use cases. Mints ids and timestamps; storage goes through the repository port."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from search_api.clients.repository import ClientRepository
from search_api.domain.clients import Client, ClientCreate
from search_api.domain.errors import ClientNotFound


class ClientService:
    def __init__(self, repository: ClientRepository) -> None:
        self._repository = repository

    async def create(self, new_client: ClientCreate) -> Client:
        client = Client(**new_client.model_dump(), id=uuid4(), created_at=datetime.now(UTC))
        await self._repository.add(client)
        return client

    async def get(self, client_id: str) -> Client:
        """The client with this id. A malformed id is just an id no client has: ClientNotFound."""
        try:
            parsed_id = UUID(client_id)
        except ValueError as exc:
            raise ClientNotFound from exc
        client = await self._repository.get(parsed_id)
        if client is None:
            raise ClientNotFound
        return client
