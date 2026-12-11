"""Behaviour every DocumentCandidateRepository adapter must share (D-014, D-033).

Subclass in each lane and provide `clients`, `documents` (repositories to store through) and
`candidates` (the adapter under test, over the same data): in-memory in `tests/unit`, Postgres in
`tests/db`. Queries arrive normalised (`search/normalizer.py`). Every query word must occur in the
title or the content; letter case and accents are ignored. English stemming and stop words are
Postgres-only (tested in `tests/db`).
"""

from datetime import timedelta
from uuid import UUID

import pytest

from search_api.clients.repository import ClientRepository
from search_api.documents.repository import DocumentRepository
from search_api.domain.documents import Document
from search_api.domain.search import CONTENT_PREVIEW_CHARS, DocumentCandidate
from search_api.search.candidates import (
    HIGHLIGHT_MAX_FRAGMENTS,
    HIGHLIGHT_MAX_WORDS,
    DocumentCandidateRepository,
)
from tests.contracts.client_repository import make_client
from tests.contracts.document_repository import T0, make_document

POOL = 50


class DocumentCandidateRepositoryContract:
    @pytest.fixture
    async def owner(self, clients: ClientRepository) -> UUID:
        noah = make_client(first_name="Noah", last_name="Wealthy", email="noah@wealthy.com")
        await clients.add(noah)
        return noah.id

    @pytest.fixture
    async def seeded(self, documents: DocumentRepository, owner: UUID) -> dict[str, Document]:
        stored = {
            "cap_table": make_document(
                owner,
                title="Angel investment cap table",
                content="Capitalization table of a seed-stage fintech startup showing a stake.",
            ),
            "statement": make_document(
                owner,
                title="Bank statement June",
                content="Monthly statement. Includes the angel round transfer for the cap table.",
                created_at=T0 + timedelta(minutes=1),
            ),
            "garcia": make_document(
                owner,
                title="Tax return",
                content="Annual tax return of María García, Madrid.",
                created_at=T0 + timedelta(minutes=2),
            ),
        }
        for document in stored.values():
            await documents.add(document)
        return stored

    async def find(
        self, candidates: DocumentCandidateRepository, query: str
    ) -> dict[str, DocumentCandidate]:
        """Matched document title → candidate."""
        return {c.document.title: c for c in await candidates.find(query, limit=POOL)}

    async def test_title_words_find_the_document_with_a_marked_snippet(self, candidates, seeded):
        found = await self.find(candidates, "angel investment")

        hit = found["Angel investment cap table"]
        assert hit.matched_fields == ["title"]
        assert "<mark>Angel</mark>" in hit.highlight
        assert hit.document.id == seeded["cap_table"].id
        assert hit.document.client_id == seeded["cap_table"].client_id

    async def test_content_words_find_the_document_and_the_snippet_shows_them(
        self, candidates, seeded
    ):
        found = await self.find(candidates, "fintech startup")

        [hit] = found.values()
        assert hit.matched_fields == ["content"]
        assert "<mark>fintech</mark>" in hit.highlight

    async def test_words_split_over_title_and_content_report_both_fields(self, candidates, seeded):
        found = await self.find(candidates, "investment capitalization")

        assert found["Angel investment cap table"].matched_fields == ["title", "content"]

    async def test_every_query_word_must_occur(self, candidates, seeded):
        assert await self.find(candidates, "cap table pizza") == {}

    async def test_a_title_match_outranks_a_content_only_match(self, candidates, seeded):
        found = await candidates.find("cap table", limit=POOL)

        assert [c.document.title for c in found] == [
            "Angel investment cap table",
            "Bank statement June",
        ]
        assert found[0].rank > found[1].rank > 0

    async def test_letter_case_and_accents_are_ignored(self, candidates, seeded):
        assert set(await self.find(candidates, "CAP TABLE")) >= {"Angel investment cap table"}
        assert set(await self.find(candidates, "maria garcia")) == {"Tax return"}
        assert set(await self.find(candidates, "MARÍA")) == {"Tax return"}

    async def test_hits_carry_a_content_preview_not_the_content(self, candidates, documents, owner):
        long = make_document(owner, title="Meeting notes", content="estate " * 1000)
        await documents.add(long)

        [hit] = await candidates.find("estate", limit=POOL)

        assert hit.document.content_preview == long.content[:CONTENT_PREVIEW_CHARS]
        # Fragments joined by " … ": one more token per fragment at most.
        assert len(hit.highlight.split()) <= HIGHLIGHT_MAX_FRAGMENTS * (HIGHLIGHT_MAX_WORDS + 1)

    async def test_a_document_is_found_as_soon_as_it_is_added(self, candidates, documents, owner):
        assert await self.find(candidates, "passport") == {}

        await documents.add(make_document(owner, title="Passport scan", content="Copy."))

        assert set(await self.find(candidates, "passport")) == {"Passport scan"}

    async def test_pool_is_capped_at_the_limit_keeping_the_best(self, candidates, seeded):
        found = await candidates.find("cap table", limit=1)

        assert [c.document.title for c in found] == ["Angel investment cap table"]

    async def test_equal_ranks_list_the_newest_first(self, candidates, documents, owner):
        for minute in range(3):
            created_at = T0 + timedelta(minutes=minute)
            await documents.add(
                make_document(
                    owner, title=f"Payslip {minute}", content="Salary.", created_at=created_at
                )
            )

        found = await candidates.find("salary", limit=POOL)

        assert [c.document.title for c in found] == ["Payslip 2", "Payslip 1", "Payslip 0"]

    @pytest.mark.parametrize(
        "query", ["", "%", "' OR '1'='1", "cap & !table | x:*", "'; DROP TABLE documents; --"]
    )
    async def test_odd_input_is_matched_as_words_never_as_syntax(self, candidates, seeded, query):
        found = await self.find(candidates, query)

        assert len(found) < len(seeded)

    async def test_search_operators_are_plain_words(self, candidates, seeded):
        # `&`, `!`, `|`, `:*` are tsquery syntax; here they separate words, so `!table` still
        # requires "table" rather than excluding it.
        found = await self.find(candidates, "cap & !table")

        assert set(found) == {"Angel investment cap table", "Bank statement June"}
