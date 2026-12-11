"""Port for document storage. Adapters: `in_memory` (tests, offline) and `postgres`."""

from typing import Protocol
from uuid import UUID

from search_api.domain.documents import Document


class DocumentRepository(Protocol):
    async def add(self, document: Document) -> None:
        """Store a new document. Raises ClientNotFound if its client does not exist."""
        ...

    async def get(self, document_id: UUID) -> Document | None: ...

    async def list_for_client(self, client_id: UUID) -> list[Document]:
        """The client's documents, newest first (ties: higher id first)."""
        ...
