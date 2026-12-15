"""Document use cases. Mints ids and timestamps; storage goes through the repository port."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from search_api.clients.service import ClientService
from search_api.documents.chunker import chunk
from search_api.documents.repository import Chunks, DocumentIndex, DocumentRepository
from search_api.domain.documents import Document, DocumentCreate, FileText
from search_api.domain.errors import DocumentLimitReached, DocumentNotFound
from search_api.domain.paging import DocumentPosition, Page, fit
from search_api.embeddings import Embedder
from search_api.summaries import Summarizer, SummaryResult


async def embed_document(document: DocumentCreate, embedder: Embedder) -> Chunks:
    texts = chunk(document.title, document.content)
    vectors = await embedder.passages(texts)
    return list(zip(texts, vectors, strict=True))


class DocumentService:
    def __init__(
        self,
        repository: DocumentRepository,
        clients: ClientService,
        embedder: Embedder,
        summarizer: Summarizer,
        *,
        max_documents: int,
    ) -> None:
        self._repository = repository
        self._clients = clients
        self._embedder = embedder
        self._summarizer = summarizer
        self._max_documents = max_documents

    async def check_capacity(self, client_id: str) -> UUID:
        client = await self._clients.get(client_id)
        if await self._repository.count() >= self._max_documents:
            raise DocumentLimitReached
        return client.id

    async def create(self, client_id: str, new_document: DocumentCreate) -> Document:
        """Raises ClientNotFound for a malformed or unknown client id, DocumentLimitReached when
        the store is full. Both are checked before any summary or embedding work."""
        owner = await self.check_capacity(client_id)
        result, chunks = await self._summarize_and_embed(new_document)
        document = Document(
            summary=result.summary,
            summary_source=result.source,
            tags=result.tags,
            **new_document.model_dump(),
            pdf_page_starts=new_document.pdf_page_starts
            if isinstance(new_document, FileText)
            else [],
            id=uuid4(),
            client_id=owner,
            created_at=datetime.now(UTC),
        )
        await self._repository.add(document, chunks)
        return document

    async def _summarize_and_embed(
        self, new_document: DocumentCreate
    ) -> tuple[SummaryResult, Chunks]:
        """Both at once. A failure cancels the other and is raised as itself, not as a group."""
        try:
            async with asyncio.TaskGroup() as group:
                summary = group.create_task(self._summarizer.summarize(new_document.content))
                chunks = group.create_task(embed_document(new_document, self._embedder))
        except ExceptionGroup as failed:
            raise failed.exceptions[0]  # noqa: B904 - its own __cause__ stays
        return summary.result(), chunks.result()

    async def delete(self, document_id: str) -> None:
        # UUID() accepts stray hyphens. Only delete by the canonical id we return.
        key = _parse_id(document_id)
        if str(key) != document_id.lower() or not await self._repository.delete(key):
            raise DocumentNotFound

    async def get(self, document_id: str) -> Document:
        """The document with this id. A malformed id is just an id no document has."""
        document = await self._repository.get(_parse_id(document_id))
        if document is None:
            raise DocumentNotFound
        return document

    async def list_for_client(
        self, client_id: str, limit: int, cursor: str | None
    ) -> Page[Document]:
        """The client's documents, newest first. Raises ClientNotFound for a bad client id."""
        client = await self._clients.get(client_id)
        scope = f"documents/{client.id}"
        after = DocumentPosition.parse(cursor, scope) if cursor is not None else None
        rows = await self._repository.list_for_client(client.id, limit + 1, after)
        items = fit(rows, limit)
        if len(items) == len(rows):
            return Page(items)
        last = items[-1]
        return Page(items, DocumentPosition(created_at=last.created_at, id=last.id).token(scope))


async def reindex(repository: DocumentIndex, embedder: Embedder) -> int:
    """One document in memory at a time. Replace each index atomically, after inference."""
    count = 0
    after = None
    while keys := await repository.ids(after, 256):
        for key in keys:
            document = await repository.get(key)
            if document is not None:
                chunks = await embed_document(document, embedder)
                if await repository.replace_chunks(key, chunks):
                    count += 1
        after = keys[-1]
    return count


def _parse_id(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise DocumentNotFound from exc
