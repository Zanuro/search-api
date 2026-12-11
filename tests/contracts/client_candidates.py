"""Behaviour every ClientCandidateRepository adapter must share (D-006, D-014).

Subclass in each lane and provide `clients` (a ClientRepository to store clients through) and
`candidates` (the adapter under test, over the same data): in-memory in `tests/unit`, Postgres in
`tests/db`. Queries arrive normalised (`search/normalizer.py`); letter case is the adapter's job.
"""

from datetime import UTC, datetime, timedelta

import pytest

from search_api.clients.repository import ClientRepository
from search_api.domain.clients import Client
from search_api.search.candidates import ClientCandidateRepository
from tests.contracts.client_repository import make_client

POOL = 50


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

    async def test_email_domain_words_match_with_spaces(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await self.find(candidates, "tanaka family office") == {
            seeded["akira"].email: {"email"}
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

    async def test_unrelated_text_matches_nothing(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await candidates.find("quantum chromodynamics", limit=POOL) == []

    async def test_like_wildcards_in_the_query_are_literal(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await self.find(candidates, "100%") == {seeded["akira"].email: {"description"}}
        assert await candidates.find("j_hn", limit=POOL) == []
        assert await candidates.find("senior%funds", limit=POOL) == []
        assert await candidates.find("\\", limit=POOL) == []

    async def test_sql_text_is_just_text(
        self, candidates: ClientCandidateRepository, seeded: dict[str, Client]
    ):
        assert await candidates.find("' OR '1'='1", limit=POOL) == []
        assert await candidates.find("'; DROP TABLE clients; --", limit=POOL) == []
        assert len(await candidates.find("neviswealth", limit=POOL)) == 1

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
