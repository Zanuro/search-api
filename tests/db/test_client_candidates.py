"""Client matching against real Postgres (D-006, D-032, D-061, D-063).

Matching is Postgres-only: which clients a query finds, their tier, fields and trigram
similarity. The in-memory Fake is scripted and only shares the ordering contract
(`tests/contracts/client_candidates.py`). The matching cases below ran against both adapters
until TASK-040 moved them here.
"""

from collections.abc import AsyncIterator

import pytest
from psycopg_pool import AsyncConnectionPool

from search_api.clients.postgres import PostgresClientRepository
from search_api.clients.repository import ClientRepository
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.domain.clients import Client
from search_api.domain.errors import DatabaseUnavailable
from search_api.domain.search import ClientCandidate
from search_api.search.candidates import ClientCandidateRepository
from search_api.search.postgres import PostgresClientCandidates
from tests.contracts.client_candidates import POOL, ClientCandidateRepositoryContract
from tests.contracts.client_repository import make_client

JON_DOE_VS_JOHN_DOE = 6 / 11  # pg_trgm similarity('jon doe', 'john doe')


@pytest.fixture
async def pool(empty_database: str) -> AsyncIterator[AsyncConnectionPool]:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with make_pool(empty_database) as pool:
        yield pool


class TestPostgresClientCandidates(ClientCandidateRepositoryContract):
    @pytest.fixture
    def clients(self, pool: AsyncConnectionPool) -> PostgresClientRepository:
        return PostgresClientRepository(pool)

    @pytest.fixture
    def candidates(self, pool: AsyncConnectionPool) -> PostgresClientCandidates:
        return PostgresClientCandidates(pool)

    def script(
        self, candidates: ClientCandidateRepository, query: str, *found: ClientCandidate
    ) -> None:
        """Postgres matches the stored rows itself."""

    @pytest.fixture
    async def seeded(self, clients: ClientRepository) -> dict[str, Client]:
        people = {"john": john(), "akira": akira(), "sofia": sofia()}
        for client in people.values():
            await clients.add(client)
        return people

    async def find(self, candidates: ClientCandidateRepository, query: str) -> dict[str, set[str]]:
        """Matched client email → matched fields."""
        found = await candidates.find(query, limit=POOL)
        return {c.client.email: set(c.matched_fields) for c in found}

    async def test_company_name_finds_the_client_by_email_domain_in_any_case(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        found = await candidates.find("NevisWealth", limit=POOL)

        assert [c.client for c in found] == [seeded["john"]]
        assert found[0].matched_fields == ["email"]
        assert found[0].tier == "substring"

    async def test_email_domain_words_match_with_spaces(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        # Every term is in the email; `tanaka` is also the last name.
        assert await self.find(candidates, "tanaka family office") == {
            seeded["akira"].email: {"last_name", "email"}
        }

    async def test_email_local_part_words_match_with_spaces(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        found = await self.find(candidates, "sofia rossi")

        assert set(found) == {seeded["sofia"].email}
        assert "email" in found[seeded["sofia"].email]

    async def test_first_and_last_name_match_on_their_own(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await self.find(candidates, "akira") == {seeded["akira"].email: {"first_name"}}
        # `doe` is also in the email's local part (`john.doe`).
        assert await self.find(candidates, "DOE") == {seeded["john"].email: {"last_name", "email"}}

    async def test_full_name_matches_both_name_fields(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        found = await self.find(candidates, "Sofia Rossi")

        assert {"first_name", "last_name"} <= found[seeded["sofia"].email]

    async def test_description_words_match(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await self.find(candidates, "Vineyard") == {seeded["sofia"].email: {"description"}}

    async def test_a_client_without_description_still_matches_by_name(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        await clients.add(make_client(first_name="Jane", description=""))

        assert await self.find(candidates, "jane") == {"john.doe@neviswealth.com": {"first_name"}}

    async def test_unrelated_text_matches_nothing(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await candidates.find("quantum chromodynamics", limit=POOL) == []

    async def test_like_wildcards_in_the_query_are_literal(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await self.find(candidates, "100%") == {seeded["akira"].email: {"description"}}
        assert await candidates.find("j_hn", limit=POOL) == []
        # Unescaped, `jo%oe` would match `john doe` (descriptions match by words, not LIKE).
        assert await candidates.find("jo%oe", limit=POOL) == []
        assert await candidates.find("\\", limit=POOL) == []

    async def test_regex_symbols_in_the_query_are_literal(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        for query in ("j.hn", "john|x", "^john", "doe$", "jo.*", "[a", "a{2", "(", "o\\"):
            found = await candidates.find(query, limit=POOL)  # `john|x` is still a close typo
            assert [c for c in found if c.tier in ("exact", "substring")] == [], query
        assert len(await candidates.find("john.doe", limit=POOL)) == 1

    async def test_sql_text_is_just_text(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await candidates.find("' OR '1'='1", limit=POOL) == []
        assert await candidates.find("'; DROP TABLE clients; --", limit=POOL) == []
        assert len(await candidates.find("neviswealth", limit=POOL)) == 1

    async def test_exact_email_in_any_letter_case_is_an_exact_match(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        [found] = await candidates.find("JOHN.DOE@NevisWealth.com", limit=POOL)

        assert (found.client, found.tier) == (seeded["john"], "exact")
        assert found.matched_fields == ["email"]

    async def test_full_name_in_either_order_is_an_exact_match(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        for query in ("sofia rossi", "Rossi Sofia"):
            [found] = await candidates.find(query, limit=POOL)

            assert (found.client, found.tier) == (seeded["sofia"], "exact")
            assert {"first_name", "last_name"} <= set(found.matched_fields)

    async def test_every_term_in_the_name_or_email_is_a_substring_match(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        [found] = await candidates.find("tanak akir", limit=POOL)

        assert (found.client, found.tier) == (seeded["akira"], "substring")
        assert set(found.matched_fields) == {"first_name", "last_name", "email"}

    async def test_a_term_must_start_a_word_to_be_a_substring_match(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        ann = make_client(first_name="Ann", last_name="Lee", email="ann.lee@example.org")
        annabel = make_client(first_name="Annabel", last_name="Moss", email="am@example.org")
        joanna = make_client(first_name="Joanna", last_name="Kay", email="jk@example.org")
        hannah = make_client(first_name="Hannah", last_name="Ray", email="hr@example.org")
        for client in (ann, annabel, joanna, hannah):
            await clients.add(client)

        found = await candidates.find("ann", limit=POOL)

        # `ann` is inside `joanna` and `hannah` but starts no word of theirs.
        assert [(c.client, c.tier) for c in found] == [(ann, "exact"), (annabel, "substring")]
        # One letter finds the words it starts, not every client whose name contains it.
        assert {c.client.id for c in await candidates.find("a", limit=POOL)} == {
            ann.id,
            annabel.id,
        }

    @pytest.mark.parametrize(
        ("query", "who"),
        [
            ("NevisWealth", "john"),
            ("neviswealth.com", "john"),
            ("john", "john"),
            ("doe", "john"),
            ("john doe", "john"),
            ("jo", "john"),
            ("sof", "sofia"),
            ("ross sof", "sofia"),
            ("a.tanaka", "akira"),
            ("john.doe", "john"),
            ("doe@neviswealth", "john"),
            ("rossiwines", "sofia"),
            ("family", "akira"),
            ("tanaka-family-office", "akira"),
        ],
    )
    async def test_word_starts_of_names_and_email_parts_still_match(
        self,
        candidates: ClientCandidateRepository,
        seeded: dict[str, Client],
        query: str,
        who: str,
    ):
        found = await candidates.find(query, limit=POOL)

        assert [c.client for c in found if c.tier in ("exact", "substring")] == [seeded[who]]

    async def test_the_email_top_level_domain_is_not_a_word_to_match(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        # Otherwise `com` would find every `.com` client and `it` every `.it` one.
        for query in ("com", "jp", "it"):
            assert await candidates.find(query, limit=POOL) == [], query
        # A term that starts before the top-level domain still reaches into it.
        for query in ("neviswealth.com", "@neviswealth.com"):
            assert await self.find(candidates, query) == {seeded["john"].email: {"email"}}, query

    async def test_a_small_typo_in_the_full_name_is_a_fuzzy_match(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        [found] = await candidates.find("Jon Doe", limit=POOL)

        assert (found.client, found.tier) == (seeded["john"], "fuzzy")
        assert found.matched_fields == ["first_name", "last_name"]
        assert found.similarity == pytest.approx(JON_DOE_VS_JOHN_DOE, abs=1e-6)

    async def test_accents_do_not_matter_either_way(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        maria = make_client(first_name="María", last_name="García", email="maria@example.com")
        jose = make_client(first_name="Jose", last_name="Perez", email="jose@example.com")
        await clients.add(maria)
        await clients.add(jose)

        [found] = await candidates.find("MARIA GARCIA", limit=POOL)
        assert (found.client, found.tier) == (maria, "exact")
        [found] = await candidates.find("José", limit=POOL)
        assert (found.client, found.tier) == (jose, "exact")

    async def test_description_matches_whole_words_and_needs_all_of_them(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        [found] = await candidates.find("vineyard inherited", limit=POOL)
        assert (found.client, found.tier) == (seeded["sofia"], "description")
        assert found.matched_fields == ["description"]

        assert await candidates.find("vine", limit=POOL) == []
        assert await candidates.find("vineyard lawyer", limit=POOL) == []


def john() -> Client:
    return make_client(
        first_name="John",
        last_name="Doe",
        email="john.doe@neviswealth.com",
        description="Senior partner. Interested in sustainable equity funds.",
    )


def akira() -> Client:
    return make_client(
        first_name="Akira",
        last_name="Tanaka",
        email="a.tanaka@tanaka-family-office.jp",
        description="Runs a family office; 100% focused on estate planning.",
    )


def sofia() -> Client:
    return make_client(
        first_name="Sofia",
        last_name="Rossi",
        email="sofia.rossi@rossiwines.it",
        description="Inherited a vineyard business.",
    )


async def test_description_words_are_stemmed_and_stop_words_ignored(pool: AsyncConnectionPool):
    rossi = sofia()
    await PostgresClientRepository(pool).add(rossi)
    candidates = PostgresClientCandidates(pool)

    for query in ("vineyards", "the vineyard", "inheriting a vineyard"):
        [found] = await candidates.find(query, limit=10)
        assert (found.client, found.tier) == (rossi, "description"), query


async def test_unreachable_database_raises_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresClientCandidates(pool).find("NevisWealth", limit=10)
