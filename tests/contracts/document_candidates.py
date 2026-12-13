"""Behaviour every DocumentCandidateRepository adapter must share (D-014, D-033, D-063).

Subclass in each lane and provide `clients`, `documents` (repositories to store through),
`candidates` (the adapter under test, over the same data) and `script`: in-memory in
`tests/unit`, Postgres in `tests/db`. The shared part is what a scripted Fake can honour too:
semantic search over stored chunks, and keyword candidates ordered best rank first, then newest,
capped at the limit. Keyword matching itself (which documents a query or a concept-map
expansion finds, their fields, ranks and snippets) is Postgres-only and tested in
`tests/db/test_document_candidates.py` (D-063).
"""

from datetime import timedelta
from uuid import UUID

import pytest

from search_api.clients.repository import ClientRepository
from search_api.domain.documents import Document
from search_api.domain.search import (
    CONTENT_PREVIEW_CHARS,
    DocumentCandidate,
    DocumentField,
    DocumentSummary,
)
from search_api.search.candidates import DocumentCandidateRepository
from tests.contracts.client_repository import make_client
from tests.contracts.document_repository import T0, make_document

POOL = 50


def candidate(
    document: Document, rank: float, *fields: DocumentField, terms: tuple[str, ...] = ()
) -> DocumentCandidate:
    summary = DocumentSummary(
        owner_name="Noah Wealthy",
        id=document.id,
        client_id=document.client_id,
        title=document.title,
        content_preview=document.content[:CONTENT_PREVIEW_CHARS],
        summary=document.summary,
        created_at=document.created_at,
    )
    return DocumentCandidate(
        document=summary,
        matched_fields=list(fields),
        matched_terms=list(terms),
        rank=rank,
        highlight=document.title,
    )


class DocumentCandidateRepositoryContract:
    def script(
        self, candidates: DocumentCandidateRepository, query: str, *found: DocumentCandidate
    ) -> None:
        """Tell the adapter which documents `query` matches: the Fake is scripted, Postgres
        matches the stored rows itself."""
        raise NotImplementedError

    @pytest.fixture
    async def owner(self, clients: ClientRepository) -> UUID:
        noah = make_client(first_name="Noah", last_name="Wealthy", email="noah@wealthy.com")
        await clients.add(noah)
        return noah.id

    async def test_semantic_search_scores_each_document_by_its_best_chunk(
        self, documents, candidates, owner
    ):
        query = [1.0] + [0.0] * 383
        close = [0.8, 0.6] + [0.0] * 382
        grant, bill = make_document(owner), make_document(owner)
        await documents.add(grant, [("earlier", close), ("Restricted stock units", query)])
        await documents.add(bill, [("other", close)])

        first, second = await candidates.nearest(query, limit=3)

        assert first.document.id == grant.id
        assert first.document.owner_name == "Noah Wealthy"
        assert first.document.summary == grant.summary
        assert first.rank == pytest.approx(1.0)
        assert first.matched_terms == []
        assert first.highlight == "Restricted stock units"
        assert second.document.id == bill.id
        assert second.rank == pytest.approx(0.8)
        assert await candidates.nearest(query, limit=1) == [first]

    async def test_years_apply_before_the_semantic_limit(self, candidates, documents, owner):
        query = [1.0] + [0.0] * 383
        wrong = make_document(owner, title="Budget 2022", content="Ref 120231.", tags=["2023"])
        right = make_document(owner, title="Budget 2022", content="Details " * 70 + "until 2023.")
        await documents.add(wrong, [("closer", query)])
        await documents.add(right, [("second", [0.8, 0.6] + [0.0] * 382)])

        for scope in (None, [owner]):
            hits = await candidates.nearest(query, 1, years=("2022", "2023"), owners=scope)
            assert [hit.document.id for hit in hits] == [right.id]
        assert not await candidates.nearest(query, 1, years=("2023",), owners=[])

    async def test_generated_year_tag_cannot_override_a_different_filing_year(
        self, candidates, documents, owner
    ):
        filing = make_document(owner, title="Tax return 2021", content="Filed.", tags=["2024"])
        await documents.add(filing)
        assert not await candidates.find("2024", limit=1)
        assert [c.document.id for c in await candidates.find("2021", limit=1)] == [filing.id]

    async def test_pool_is_capped_at_the_limit_keeping_the_best(self, candidates, documents, owner):
        title = make_document(owner, title="Angel investment cap table", content="Seed round.")
        body = make_document(
            owner,
            title="Bank statement June",
            content="Includes the angel round transfer for the cap table.",
            created_at=T0 + timedelta(minutes=1),
        )
        for document in (title, body):
            await documents.add(document)
        self.script(
            candidates,
            "cap table",
            candidate(body, 0.1, "content", terms=("cap table",)),
            candidate(title, 0.6, "title", terms=("cap table",)),
        )

        found = await candidates.find("cap table", limit=1)

        assert [c.document.id for c in found] == [title.id]
        assert found[0].document.owner_name == "Noah Wealthy"

    async def test_equal_ranks_list_the_newest_first(self, candidates, documents, owner):
        payslips = [
            make_document(
                owner,
                title=f"Payslip {minute}",
                content="Salary.",
                created_at=T0 + timedelta(minutes=minute),
            )
            for minute in range(3)
        ]
        for document in payslips:
            await documents.add(document)
        self.script(
            candidates,
            "salary",
            *(candidate(d, 0.1, "content", terms=("salary",)) for d in payslips),
        )

        found = await candidates.find("salary", limit=POOL)

        assert [c.document.title for c in found] == ["Payslip 2", "Payslip 1", "Payslip 0"]
