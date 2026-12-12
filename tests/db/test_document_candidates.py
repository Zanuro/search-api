"""Document keyword matching against real Postgres (D-005, D-033, D-063).

Matching is Postgres-only: which documents a query or a concept-map expansion finds, with which
fields, terms, ranks and `<mark>`ed snippets. The in-memory Fake is scripted and only shares the
ordering and semantic contract (`tests/contracts/document_candidates.py`). The matching cases
below ran against both adapters until TASK-040 moved them here.
"""

from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID

import psycopg
import pytest
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.clients.postgres import PostgresClientRepository
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.documents.repository import DocumentRepository
from search_api.domain.documents import Document
from search_api.domain.errors import DatabaseUnavailable
from search_api.domain.search import CONTENT_PREVIEW_CHARS, DocumentCandidate, QueryExpansion
from search_api.search.candidates import (
    HIGHLIGHT_MAX_FRAGMENTS,
    HIGHLIGHT_MAX_WORDS,
    DocumentCandidateRepository,
)
from search_api.search.concept_map import expand
from search_api.search.postgres_documents import PostgresDocumentCandidates
from tests.contracts.client_repository import make_client
from tests.contracts.document_candidates import POOL, DocumentCandidateRepositoryContract
from tests.contracts.document_repository import T0, make_document


def expansion(phrase: str, context: str = "") -> QueryExpansion:
    return QueryExpansion(phrase=phrase, context=context)


@pytest.fixture
async def pool(empty_database: str) -> AsyncIterator[AsyncConnectionPool]:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        yield pool


class TestPostgresDocumentCandidates(DocumentCandidateRepositoryContract):
    @pytest.fixture
    def clients(self, pool: AsyncConnectionPool) -> PostgresClientRepository:
        return PostgresClientRepository(pool)

    @pytest.fixture
    def documents(self, pool: AsyncConnectionPool) -> PostgresDocumentRepository:
        return PostgresDocumentRepository(pool)

    @pytest.fixture
    def candidates(self, pool: AsyncConnectionPool) -> PostgresDocumentCandidates:
        return PostgresDocumentCandidates(pool)

    def script(
        self, candidates: DocumentCandidateRepository, query: str, *found: DocumentCandidate
    ) -> None:
        """Postgres matches the stored rows itself."""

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

    async def test_exact_retry_checks_the_whole_inventory_or_skips_it(self, pool, documents, owner):
        from search_api.search.postgres_documents import _EXACT_RETRY

        query = [1.0] + [0.0] * 383
        grant = make_document(owner, title="RSU grant letter")
        await documents.add(make_document(owner), [("unrelated", [0.0, 1.0] + [0.0] * 382)])
        await documents.add(grant, [("grant", query)])
        params = {"vector": str(query), "preview": CONTENT_PREVIEW_CHARS, "limit": 1}
        async with pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(_EXACT_RETRY, {**params, "cap": 2})
            [hit] = await cur.fetchall()
            assert hit["id"] == grant.id
            await cur.execute(_EXACT_RETRY, {**params, "cap": 1})
            assert await cur.fetchall() == []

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


@pytest.fixture
async def owner(pool: AsyncConnectionPool) -> UUID:
    client = make_client()
    await PostgresClientRepository(pool).add(client)
    return client.id


async def test_words_are_stemmed_and_stop_words_ignored(pool, owner):
    documents = PostgresDocumentRepository(pool)
    await documents.add(make_document(owner, title="Cap table", content="Shares held."))
    candidates = PostgresDocumentCandidates(pool)

    for query in ("cap tables", "the cap table", "sharing"):
        [found] = await candidates.find(query, limit=10)
        assert found.document.title == "Cap table", query
    assert await candidates.find("the of and", limit=10) == []


async def test_highlight_marks_accented_words_as_written(pool, owner):
    content = "Annual tax return of María García, Madrid."
    await PostgresDocumentRepository(pool).add(make_document(owner, content=content))

    [found] = await PostgresDocumentCandidates(pool).find("maria garcia", limit=10)

    assert "<mark>María</mark> <mark>García</mark>" in found.highlight


async def test_unreachable_database_raises_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresDocumentCandidates(pool).find("cap table", limit=10)


async def test_unreachable_database_raises_database_unavailable_for_semantic_search():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresDocumentCandidates(pool).nearest([1.0] + [0.0] * 383, limit=1)


# A schema or SQL error is a bug, not an outage: it must reach the 500 handler unchanged
# instead of a retryable 503 (D-058).
async def test_missing_chunk_index_is_a_database_bug_not_unavailable(pool):
    async with pool.connection() as conn:
        await conn.execute("DROP TABLE document_chunks")
    with pytest.raises(psycopg.errors.UndefinedTable):
        await PostgresDocumentCandidates(pool).nearest([1.0] + [0.0] * 383, limit=1)


async def test_missing_tag_index_column_is_a_database_bug_not_unavailable(pool):
    async with pool.connection() as conn:
        await conn.execute("ALTER TABLE documents DROP COLUMN search_tsv")
    with pytest.raises(psycopg.errors.UndefinedColumn):
        await PostgresDocumentCandidates(pool).find("residency", limit=1)
