"""Client use cases. Mints ids and timestamps; storage goes through the repository port."""

from datetime import UTC, datetime
from uuid import uuid4

from search_api.clients.repository import ClientRepository
from search_api.domain.clients import Client, ClientCreate


class ClientService:
    def __init__(self, repository: ClientRepository) -> None:
        self._repository = repository

    async def create(self, new_client: ClientCreate) -> Client:
        client = Client(**new_client.model_dump(), id=uuid4(), created_at=datetime.now(UTC))
        await self._repository.add(client)
        return client
