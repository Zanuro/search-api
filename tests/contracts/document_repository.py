"""Behaviour every DocumentRepository adapter must share.

Subclass in each lane and provide `clients` and `repository` fixtures over the same store: the
in-memory adapters in `tests/unit`, the Postgres adapters in `tests/db` (D-015).
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from search_api.clients.repository import ClientRepository
from search_api.documents.repository import DocumentRepository
from search_api.domain.documents import Document
from search_api.domain.errors import ClientNotFound
from tests.contracts.client_repository import make_client

T0 = datetime(2026, 12, 11, 9, 30, 15, 123456, tzinfo=UTC)


def make_document(client_id: UUID, **overrides: object) -> Document:
    fields: dict[str, object] = {
        "id": uuid4(),
        "client_id": client_id,
        "title": "Utility bill — March 2026",
        "content": "Electricity bill for 12 Harbour Road, London, issued to John Doe.",
        "created_at": T0,
        "summary": "March bill.",
        "summary_source": "llm",
        "tags": [],
    }
    return Document.model_validate(fields | overrides)


class DocumentRepositoryContract:
    @pytest.fixture
    async def john_id(self, clients: ClientRepository) -> UUID:
        john = make_client()
        await clients.add(john)
        return john.id

    async def test_added_document_reads_back_with_every_field(
        self, repository: DocumentRepository, john_id: UUID
    ):
        document = make_document(john_id, tags=["utility bill", "proof of address"])

        await repository.add(document)

        assert await repository.get(document.id) == document

    async def test_unknown_id_reads_as_none(self, repository: DocumentRepository, john_id: UUID):
        await repository.add(make_document(john_id))

        assert await repository.get(uuid4()) is None

    async def test_document_for_an_unknown_client_is_rejected_and_not_stored(
        self, repository: DocumentRepository
    ):
        orphan = make_document(uuid4())

        with pytest.raises(ClientNotFound):
            await repository.add(orphan)

        assert await repository.get(orphan.id) is None

    async def test_client_documents_are_listed_newest_first_and_only_their_own(
        self, repository: DocumentRepository, clients: ClientRepository, john_id: UUID
    ):
        jane = make_client(email="jane.roe@example.com")
        await clients.add(jane)
        oldest = make_document(john_id, created_at=T0)
        newest = make_document(john_id, created_at=T0 + timedelta(days=2))
        middle = make_document(john_id, created_at=T0 + timedelta(days=1))
        for document in (oldest, newest, middle, make_document(jane.id)):
            await repository.add(document)

        assert await repository.list_for_client(john_id) == [newest, middle, oldest]

    async def test_same_timestamp_ties_list_higher_id_first(
        self, repository: DocumentRepository, john_id: UUID
    ):
        low = make_document(john_id, id=UUID(int=1, version=4))
        high = make_document(john_id, id=UUID("ffffffff-ffff-4fff-bfff-ffffffffffff"))
        await repository.add(low)
        await repository.add(high)

        assert await repository.list_for_client(john_id) == [high, low]

    async def test_client_without_documents_lists_empty(
        self, repository: DocumentRepository, john_id: UUID
    ):
        assert await repository.list_for_client(john_id) == []

    async def test_reindex_walks_bounded_id_batches(self, repository, john_id):
        ids = [UUID(int=i) for i in (3, 1, 2)]
        for key in ids:
            await repository.add(make_document(john_id, id=key))
        first = await repository.ids(None, 2)
        assert first == sorted(ids)[:2]
        assert await repository.ids(first[-1], 2) == [max(ids)]

    async def test_delete_while_reindex_is_embedding_skips_vanished_document(
        self, repository, clients, john_id
    ):
        from search_api.documents.service import reindex
        from search_api.embeddings.fake import FakeEmbedder

        class DeleteDuringEmbedding(FakeEmbedder):
            async def passages(self, texts):
                await clients.delete(john_id)
                return await super().passages(texts)

        doc = make_document(john_id)
        await repository.add(doc)
        assert await reindex(repository, DeleteDuringEmbedding()) == 0
        assert await repository.get(doc.id) is None
