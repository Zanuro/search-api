"""In-memory document repository: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`."""

from uuid import UUID

from search_api.clients.repository import ClientRepository
from search_api.documents.repository import Chunks
from search_api.domain.documents import Document
from search_api.domain.errors import ClientNotFound


class InMemoryDocumentRepository:
    def __init__(self, clients: ClientRepository) -> None:
        self._clients = clients
        self._chunks: dict[UUID, Chunks] = {}
        self._documents: dict[UUID, Document] = {}

    async def add(self, document: Document, chunks: Chunks = ()) -> None:
        """Raises ClientNotFound like the Postgres foreign key to `clients`."""
        if await self._clients.get(document.client_id) is None:
            raise ClientNotFound
        self._documents[document.id] = document
        self._chunks[document.id] = chunks

    def chunks(self, document_id: UUID) -> Chunks:
        return self._chunks[document_id]

    async def get(self, document_id: UUID) -> Document | None:
        return self._documents.get(document_id)

    async def list_for_client(self, client_id: UUID) -> list[Document]:
        owned = [doc for doc in self._documents.values() if doc.client_id == client_id]
        return sorted(owned, key=lambda doc: (doc.created_at, doc.id.bytes), reverse=True)

    def list_all(self) -> list[Document]:
        """Every stored document (Fake-only: the in-memory search adapter scans them)."""
        return list(self._documents.values())

    async def ids(self) -> list[UUID]:
        return list(self._documents)

    async def replace_chunks(self, document_id: UUID, chunks: Chunks) -> None:
        self._chunks[document_id] = chunks
