"""Port for client storage. Adapters: `in_memory` (tests, offline) and `postgres`."""

from typing import Protocol
from uuid import UUID

from search_api.domain.clients import Client


class ClientRepository(Protocol):
    async def add(self, client: Client) -> None: ...

    async def get(self, client_id: UUID) -> Client | None: ...
