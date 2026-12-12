"""Behaviour every ClientCandidateRepository adapter must share (D-006, D-014).

Subclass in each lane and provide `clients` (a ClientRepository to store clients through) and
`candidates` (the adapter under test, over the same data): in-memory in `tests/unit`, Postgres in
`tests/db`. Queries arrive normalised (`search/normalizer.py`); letter case and accents are the
adapter's job. Tiers (strongest first): `exact` > `substring` > `fuzzy` > `description` (D-006).
"""

from datetime import UTC, datetime, timedelta

import pytest

from search_api.clients.repository import ClientRepository
from search_api.domain.clients import Client
from search_api.search.candidates import ClientCandidateRepository
from tests.contracts.client_repository import make_client

POOL = 50
JON_DOE_VS_JOHN_DOE = 6 / 11  # pg_trgm similarity('jon doe', 'john doe')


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


class ClientCandidateRepositoryContract:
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
        await clients.add(make_client(first_name="Jane", description=None))

        assert await self.find(candidates, "jane") == {"john.doe@neviswealth.com": {"first_name"}}

    async def test_a_blank_query_matches_nothing(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await candidates.find("", limit=POOL) == []
        assert await candidates.find("   ", limit=POOL) == []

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

    async def test_the_pool_keeps_the_strongest_matches_when_capped(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        start = datetime(2026, 12, 11, tzinfo=UTC)
        exact = make_client(email="j1@example.com", created_at=start)
        typo = make_client(
            first_name="Jon", email="j2@example.com", created_at=start + timedelta(1)
        )
        await clients.add(exact)
        await clients.add(typo)

        found = await candidates.find("John Doe", limit=1)

        assert [(c.client, c.tier) for c in found] == [(exact, "exact")]

    async def test_the_pool_keeps_the_newest_clients_when_capped(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        start = datetime(2026, 12, 11, tzinfo=UTC)
        added = [
            make_client(email=f"doe{n}@example.com", created_at=start + timedelta(minutes=n))
            for n in range(4)
        ]
        for client in added:
            await clients.add(client)

        found = await candidates.find("doe", limit=2)

        assert [c.client for c in found] == [added[3], added[2]]

    async def test_continuation_across_tiers(self, clients, candidates):
        from search_api.domain.paging import ClientPosition

        for i, name in enumerate(["John Doe", "Jon Doe", "Jon Snow", "Alex Grey"]):
            first, last = name.split()
            await clients.add(
                make_client(
                    first_name=first,
                    last_name=last,
                    email=f"x{i}@example.org",
                    description="Jon Doe",
                )
            )
        expected = await candidates.find("Jon Doe", 10)
        assert len(expected) == 4
        for i, candidate in enumerate(expected):
            after = ClientPosition.from_candidate(candidate)
            assert await candidates.find("Jon Doe", 1, after) == expected[i + 1 : i + 2]
