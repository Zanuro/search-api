"""The client candidate Fake: scripted answers, a plain substring match otherwise (D-063)."""

import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.search import ClientCandidate
from search_api.search.candidates import ClientCandidateRepository
from search_api.search.in_memory import InMemoryClientCandidates
from tests.contracts.client_candidates import POOL, ClientCandidateRepositoryContract, candidate
from tests.contracts.client_repository import make_client


class TestInMemoryClientCandidates(ClientCandidateRepositoryContract):
    @pytest.fixture
    def clients(self) -> InMemoryClientRepository:
        return InMemoryClientRepository()

    @pytest.fixture
    def candidates(self, clients: InMemoryClientRepository) -> InMemoryClientCandidates:
        return InMemoryClientCandidates(clients)

    def script(
        self, candidates: ClientCandidateRepository, query: str, *found: ClientCandidate
    ) -> None:
        assert isinstance(candidates, InMemoryClientCandidates)
        candidates.script(query, *found)


async def test_a_scripted_query_returns_only_the_scripted_candidates():
    clients = InMemoryClientRepository()
    john, jane = make_client(), make_client(first_name="Jane", email="jane@example.org")
    await clients.add(john)
    await clients.add(jane)
    fake = InMemoryClientCandidates(clients)

    fake.script("Jon Doe", candidate(john, "fuzzy", "first_name", "last_name", similarity=0.55))

    assert [(c.client, c.tier) for c in await fake.find("Jon Doe", POOL)] == [(john, "fuzzy")]


async def test_an_unscripted_query_is_a_plain_case_insensitive_substring_match():
    # Fakes mode (`SEARCH_API_USE_FAKES`) has no script, so local demos still find clients.
    clients = InMemoryClientRepository()
    john = make_client(description="Senior partner.")
    await clients.add(john)
    fake = InMemoryClientCandidates(clients)

    [inside_a_word] = await fake.find("WEALTH", POOL)
    [described] = await fake.find("partner", POOL)

    assert (inside_a_word.tier, inside_a_word.matched_fields) == ("substring", ["email"])
    assert (described.tier, described.matched_fields) == ("description", ["description"])
    assert await fake.find("Jon Doe", POOL) == []  # no typo tolerance: that is Postgres
