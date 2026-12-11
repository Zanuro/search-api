"""Document use cases. Mints ids and timestamps; storage goes through the repository port."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from search_api.clients.service import ClientService
from search_api.documents.repository import DocumentRepository
from search_api.domain.documents import Document, DocumentCreate
from search_api.domain.errors import DocumentNotFound


class DocumentService:
    def __init__(self, repository: DocumentRepository, clients: ClientService) -> None:
        self._repository = repository
        self._clients = clients

    async def create(self, client_id: str, new_document: DocumentCreate) -> Document:
        """Raises ClientNotFound for a malformed or unknown client id."""
        client = await self._clients.get(client_id)
        document = Document(
            **new_document.model_dump(),
            id=uuid4(),
            client_id=client.id,
            created_at=datetime.now(UTC),
        )
        await self._repository.add(document)
        return document

    async def get(self, document_id: str) -> Document:
        """The document with this id. A malformed id is just an id no document has."""
        try:
            parsed_id = UUID(document_id)
        except ValueError as exc:
            raise DocumentNotFound from exc
        document = await self._repository.get(parsed_id)
        if document is None:
            raise DocumentNotFound
        return document

    async def list_for_client(self, client_id: str) -> list[Document]:
        """The client's documents, newest first. Raises ClientNotFound for a bad client id."""
        client = await self._clients.get(client_id)
        return await self._repository.list_for_client(client.id)
