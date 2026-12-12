"""The document candidate Fake: scripted answers, a plain substring match otherwise (D-063)."""

import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.domain.search import DocumentCandidate, QueryExpansion
from search_api.search.candidates import DocumentCandidateRepository
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from tests.contracts.client_repository import make_client
from tests.contracts.document_candidates import (
    POOL,
    DocumentCandidateRepositoryContract,
    candidate,
)
from tests.contracts.document_repository import make_document


class TestInMemoryDocumentCandidates(DocumentCandidateRepositoryContract):
    @pytest.fixture
    def clients(self) -> InMemoryClientRepository:
        return InMemoryClientRepository()

    @pytest.fixture
    def documents(self, clients: InMemoryClientRepository) -> InMemoryDocumentRepository:
        return clients.documents

    @pytest.fixture
    def candidates(self, documents: InMemoryDocumentRepository) -> InMemoryDocumentCandidates:
        return InMemoryDocumentCandidates(documents)

    def script(
        self, candidates: DocumentCandidateRepository, query: str, *found: DocumentCandidate
    ) -> None:
        assert isinstance(candidates, InMemoryDocumentCandidates)
        candidates.script(query, *found)


@pytest.fixture
async def stored() -> InMemoryClientRepository:
    clients = InMemoryClientRepository()
    owner = make_client()
    await clients.add(owner)
    return clients


async def test_a_scripted_query_returns_only_the_scripted_candidates(stored):
    bill = make_document(stored.list_all()[0].id, title="Electricity bill", content="Paid.")
    await stored.documents.add(bill)
    fake = InMemoryDocumentCandidates(stored.documents)

    fake.script("address proof", candidate(bill, 0.5, "title", terms=("electricity bill",)))

    [found] = await fake.find("address proof", POOL)
    assert (found.document.id, found.matched_terms) == (bill.id, ["electricity bill"])
    # Other queries still get the substring match.
    assert [c.document.id for c in await fake.find("electricity", POOL)] == [bill.id]


async def test_an_unscripted_query_is_a_plain_case_insensitive_substring_match(stored):
    # Fakes mode (`SEARCH_API_USE_FAKES`) has no script, so local demos still find documents,
    # including the concept-map evidence (`address proof` → `utility bill`).
    owner = stored.list_all()[0].id
    bill = make_document(owner, title="March", content="Con Edison utility bill.", tags=["Home"])
    await stored.documents.add(bill)
    fake = InMemoryDocumentCandidates(stored.documents)
    evidence = [
        QueryExpansion(phrase="utility bill", context=""),
        QueryExpansion(phrase="payslip", context=""),
    ]

    [inside_a_word] = await fake.find("EDIS", POOL)
    [tagged] = await fake.find("home", POOL)
    [expanded] = await fake.find("address proof", POOL, evidence)

    assert (inside_a_word.matched_fields, inside_a_word.matched_terms) == (["content"], ["EDIS"])
    assert tagged.matched_fields == ["tags"]
    assert (expanded.matched_fields, expanded.matched_terms) == (["content"], ["utility bill"])
    assert await fake.find("bils", POOL) == []  # no stemming or typo tolerance: that is Postgres
