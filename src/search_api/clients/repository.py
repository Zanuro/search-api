"""Port for client storage. Adapters: `in_memory` (tests, offline) and `postgres`."""

from typing import Protocol
from uuid import UUID

from search_api.domain.clients import Client


class ClientRepository(Protocol):
    async def add(self, client: Client) -> None:
        """Store a new client. Raises DuplicateEmail if its email is taken (any letter case)."""
        ...

    async def delete(self, client_id: UUID) -> bool:
        """Cascade through owned documents and chunks. Return False if absent."""
        ...

    async def get(self, client_id: UUID) -> Client | None: ...
