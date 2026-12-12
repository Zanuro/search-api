"""Port for document storage. Adapters: `in_memory` (tests, offline) and `postgres`."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from search_api.domain.documents import Document
from search_api.domain.paging import DocumentPosition
from search_api.embeddings import Vector

type Chunks = Sequence[tuple[str, Vector]]


class DocumentRepository(Protocol):
    async def add(self, document: Document, chunks: Chunks = ()) -> None:
        """Store a document and its chunks atomically. Missing client → ClientNotFound."""
        ...

    async def delete(self, document_id: UUID) -> bool:
        """Delete one document and its search index entries. Return False if already absent."""
        ...

    async def get(self, document_id: UUID) -> Document | None: ...

    async def count(self) -> int:
        """How many documents are stored, across every client."""
        ...

    async def list_for_client(
        self, client_id: UUID, limit: int = 20, after: DocumentPosition | None = None
    ) -> list[Document]:
        """The client's documents, newest first (ties: higher id first)."""
        ...


class DocumentIndex(Protocol):
    async def ids(self, after: UUID | None, limit: int) -> list[UUID]: ...
    async def get(self, document_id: UUID) -> Document | None: ...
    async def replace_chunks(self, document_id: UUID, chunks: Chunks) -> bool: ...
