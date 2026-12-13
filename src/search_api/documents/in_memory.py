"""In-memory document repository: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`."""

from uuid import UUID

from search_api.clients.repository import ClientRepository
from search_api.documents.repository import Chunks
from search_api.domain.documents import Document
from search_api.domain.errors import ClientNotFound
from search_api.domain.paging import DocumentPosition
from search_api.uploads.in_memory import MemoryUploads


class InMemoryDocumentRepository:
    def __init__(self, clients: ClientRepository) -> None:
        self._clients = clients
        self.uploads = MemoryUploads(self)
        self._owners: dict[UUID, str] = {}
        self._chunks: dict[UUID, Chunks] = {}
        self._documents: dict[UUID, Document] = {}

    async def add(self, document: Document, chunks: Chunks = ()) -> None:
        """Raises ClientNotFound like the Postgres foreign key to `clients`."""
        owner = await self._clients.get(document.client_id)
        if owner is None:
            raise ClientNotFound
        self._owners[document.id] = f"{owner.first_name} {owner.last_name}"
        self._documents[document.id] = document
        self._chunks[document.id] = chunks

    async def delete(self, document_id: UUID) -> bool:
        self.uploads.batches.pop(document_id, None)
        return self._remove(document_id) or self.uploads.jobs.pop(document_id, None) is not None

    def delete_for_client(self, client_id: UUID) -> None:
        """Mirror the FK cascade without yielding partway through a deletion."""
        for key, job in list(self.uploads.jobs.items()):
            if job.client_id == client_id:
                self.uploads.jobs.pop(key)
                self.uploads.batches.pop(key)
        for key, entry in list(self.uploads.parts.items()):
            if entry[0] == client_id:
                self.uploads.parts.pop(key)
        for doc in self.list_all():
            if doc.client_id == client_id:
                self._remove(doc.id)

    def _remove(self, document_id: UUID) -> bool:
        if self._documents.pop(document_id, None) is None:
            return False
        del self._chunks[document_id]
        del self._owners[document_id]
        return True

    def owner_name(self, document_id: UUID) -> str:
        return self._owners[document_id]

    def chunks(self, document_id: UUID) -> Chunks:
        return self._chunks[document_id]

    async def get(self, document_id: UUID) -> Document | None:
        return self._documents.get(document_id)

    async def count(self) -> int:
        return len(self._documents) + sum(j.failures < 3 for j in self.uploads.jobs.values())

    async def list_for_client(
        self, client_id: UUID, limit: int = 20, after: DocumentPosition | None = None
    ) -> list[Document]:
        owned = [doc for doc in self._documents.values() if doc.client_id == client_id]
        if after:
            owned = [doc for doc in owned if (doc.created_at, doc.id) < after.key]
        return sorted(owned, key=lambda doc: (doc.created_at, doc.id), reverse=True)[:limit]

    def list_all(self) -> list[Document]:
        """Every stored document (Fake-only: the in-memory search adapter scans them)."""
        return list(self._documents.values())

    async def ids(self, after: UUID | None, limit: int) -> list[UUID]:
        return sorted(key for key in self._documents if after is None or key > after)[:limit]

    async def replace_chunks(self, document_id: UUID, chunks: Chunks) -> bool:
        if document_id not in self._documents:
            return False
        self._chunks[document_id] = chunks
        return True
