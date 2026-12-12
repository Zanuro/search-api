"""Behaviour every DocumentCandidateRepository adapter must share (D-014, D-033).

Subclass in each lane and provide `clients`, `documents` (repositories to store through) and
`candidates` (the adapter under test, over the same data): in-memory in `tests/unit`, Postgres in
`tests/db`. Queries arrive normalised (`search/normalizer.py`). Every query word must occur in the
title, tags or content; letter case and accents are ignored. English stemming and stop words are
Postgres-only (tested in `tests/db`). Concept-map expansions (D-005) add documents holding an
evidence phrase and its context, ranked below documents matching the query itself.
"""

from datetime import timedelta
from uuid import UUID

import pytest

from search_api.clients.repository import ClientRepository
from search_api.documents.repository import DocumentRepository
from search_api.domain.documents import Document
from search_api.domain.search import CONTENT_PREVIEW_CHARS, DocumentCandidate, QueryExpansion
from search_api.search.candidates import (
    HIGHLIGHT_MAX_FRAGMENTS,
    HIGHLIGHT_MAX_WORDS,
    DocumentCandidateRepository,
)
from search_api.search.concept_map import expand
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
        assert first.document.summary == grant.summary
        assert first.rank == pytest.approx(1.0)
        assert first.matched_terms == []
        assert first.highlight == "Restricted stock units"
        assert second.document.id == bill.id
        assert second.rank == pytest.approx(0.8)
        assert await candidates.nearest(query, limit=1) == [first]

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

    async def test_tag_matches_rank_between_title_and_content_and_explain_the_hit(
        self, candidates, documents, owner
    ):
        for fields in ({"title": "Residency"}, {"tags": ["residency"]}, {"content": "Residency"}):
            await documents.add(make_document(owner, **fields))

        title, tag, body = await candidates.find("residency", limit=POOL)

        assert title.rank > tag.rank > body.rank
        assert tag.matched_fields == ["tags"]
        assert tag.matched_terms == ["residency"]
        assert "<mark>residency</mark>" in tag.highlight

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
        assert hit.document.summary == long.summary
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


def expansion(phrase: str, context: str = "") -> QueryExpansion:
    return QueryExpansion(phrase=phrase, context=context)


class DocumentExpansionContract(DocumentCandidateRepositoryContract):
    """Concept-map expansions (D-005): `address proof` stands for `utility bill`, …"""

    @pytest.fixture
    async def bills(self, documents: DocumentRepository, owner: UUID) -> dict[str, Document]:
        stored = {
            "utility": make_document(
                owner,
                title="Electricity bill March",
                content="Con Edison electricity utility bill for 12 Main Street. Holder: John Doe.",
            ),
            "bank": make_document(
                owner,
                title="Bank statement June",
                content="Monthly statement for the current account of Maria Garcia.",
                created_at=T0 + timedelta(minutes=1),
            ),
            "scrambled": make_document(
                owner,
                title="Phone contract",
                content="The bill is paid from the utility account.",
                created_at=T0 + timedelta(minutes=2),
            ),
        }
        for document in stored.values():
            await documents.add(document)
        return stored

    async def expanded(
        self, candidates: DocumentCandidateRepository, query: str, *expansions: QueryExpansion
    ) -> dict[str, DocumentCandidate]:
        """Matched document title → candidate."""
        found = await candidates.find(query, limit=POOL, expansions=expansions)
        return {c.document.title: c for c in found}

    async def test_a_query_match_reports_the_query_as_matched_term(self, candidates, seeded):
        found = await self.find(candidates, "cap table")

        assert found["Angel investment cap table"].matched_terms == ["cap table"]

    async def test_an_evidence_phrase_finds_the_document_and_reports_the_phrase(
        self, candidates, bills
    ):
        found = await self.expanded(candidates, "address proof", expansion("utility bill"))

        hit = found["Electricity bill March"]
        assert hit.matched_terms == ["utility bill"]
        assert hit.matched_fields == ["content"]
        assert "<mark>utility</mark> <mark>bill</mark>" in hit.highlight
        assert hit.rank > 0

    async def test_every_evidence_phrase_that_hit_is_reported_in_expansion_order(
        self, candidates, bills
    ):
        found = await self.expanded(
            candidates,
            "address proof",
            expansion("utility bill"),
            expansion("electricity bill"),
            expansion("bank statement"),
        )

        assert found["Electricity bill March"].matched_terms == ["utility bill", "electricity bill"]
        assert found["Electricity bill March"].matched_fields == ["title", "content"]
        assert found["Bank statement June"].matched_terms == ["bank statement"]

    async def test_more_evidence_ranks_higher(self, candidates, bills, documents, owner):
        await documents.add(
            make_document(
                owner,
                title="Water and gas invoice",
                content="Invoice from the municipal water and gas provider. Total due EUR 96.10.",
            )
        )

        found = await candidates.find(
            "address proof", limit=POOL, expansions=expand("address proof")
        )

        # Two evidence phrases beat one, even a one-phrase match in a short title.
        assert found[0].document.title == "Electricity bill March"
        assert found[0].matched_terms == ["utility bill", "electricity bill"]
        assert {c.document.title for c in found[1:]} == {
            "Bank statement June",
            "Water and gas invoice",
        }

    async def test_evidence_words_must_stand_together_as_a_phrase(self, candidates, bills):
        found = await self.expanded(candidates, "address proof", expansion("utility bill"))

        assert "Phone contract" not in found  # "bill … utility", not "utility bill"

    async def test_evidence_phrase_must_not_bridge_separate_tags_or_content(
        self, candidates, documents, owner
    ):
        for tags in (["bill"], ["utility", "bill"], ["utility bill"]):
            await documents.add(make_document(owner, title="Records", content="Utility", tags=tags))

        [hit] = await candidates.find(
            "address proof", limit=POOL, expansions=[expansion("utility bill")]
        )

        assert hit.matched_fields == ["tags"]
        assert hit.matched_terms == ["utility bill"]

    async def test_the_context_words_stay_required(self, candidates, bills):
        johns = await self.expanded(
            candidates, "john address proof", expansion("utility bill", "john")
        )
        nobody = await self.expanded(
            candidates, "pizza address proof", expansion("utility bill", "pizza")
        )

        assert set(johns) == {"Electricity bill March"}
        assert nobody == {}

    async def test_a_query_match_outranks_an_evidence_match_in_the_same_field(
        self, candidates, bills
    ):
        found = await candidates.find(
            "bank statement", limit=POOL, expansions=[expansion("electricity bill")]
        )

        assert [c.document.title for c in found] == [
            "Bank statement June",
            "Electricity bill March",
        ]
        assert found[0].matched_terms == ["bank statement"]
        assert found[0].rank > found[1].rank > 0

    async def test_no_expansions_change_nothing(self, candidates, bills):
        assert await self.expanded(candidates, "address proof") == {}

    @pytest.mark.parametrize("context", ["' OR '1'='1", "x:* | !y", "'; DROP TABLE documents; --"])
    async def test_odd_context_is_matched_as_words_never_as_syntax(
        self, candidates, bills, context
    ):
        found = await self.expanded(
            candidates, f"address proof {context}", expansion("utility bill", context)
        )

        assert found == {}
