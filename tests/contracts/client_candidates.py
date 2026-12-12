"""Behaviour every ClientCandidateRepository adapter must share (D-006, D-014, D-063).

Subclass in each lane and provide `clients` (a ClientRepository to store clients through),
`candidates` (the adapter under test, over the same data) and `script`: in-memory in
`tests/unit`, Postgres in `tests/db`. The shared part is what a scripted Fake can honour too: a
blank query finds nothing, and the pool is ordered strongest tier, closest typo, newest client,
then capped. Matching itself (which clients a query finds, with which tier and fields) is
Postgres-only and tested in `tests/db/test_client_candidates.py` (D-063).
"""

from datetime import UTC, datetime, timedelta

from search_api.clients.repository import ClientRepository
from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField, MatchTier
from search_api.search.candidates import ClientCandidateRepository
from tests.contracts.client_repository import make_client

POOL = 50


def candidate(
    client: Client, tier: MatchTier, *fields: ClientField, similarity: float = 0.0
) -> ClientCandidate:
    return ClientCandidate(
        client=client, tier=tier, matched_fields=list(fields), similarity=similarity
    )


class ClientCandidateRepositoryContract:
    def script(
        self, candidates: ClientCandidateRepository, query: str, *found: ClientCandidate
    ) -> None:
        """Tell the adapter which clients `query` matches: the Fake is scripted, Postgres
        matches the stored rows itself."""
        raise NotImplementedError

    async def test_occupation_forms_keep_the_business_term(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        baker = make_client(description="Owns a chain of bakeries in Madrid.")
        nearby = make_client(email="second@example.net", description="Works at a bakery.")
        await clients.add(baker)
        await clients.add(nearby)
        for q in ["bakery owner", "owner of bakeries", "Madrid bakery owner"]:
            [hit] = await candidates.find(q, limit=POOL)
            assert hit.client == baker and hit.matched_fields == ["description"]
        assert await candidates.find("bicycle shop owner", limit=POOL) == []

    async def test_a_blank_query_matches_nothing(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        await clients.add(make_client())

        assert await candidates.find("", limit=POOL) == []
        assert await candidates.find("   ", limit=POOL) == []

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
        self.script(
            candidates,
            "John Doe",
            candidate(typo, "fuzzy", "first_name", "last_name", similarity=0.6),
            candidate(exact, "exact", "first_name", "last_name"),
        )

        found = await candidates.find("John Doe", limit=1)

        assert [(c.client, c.tier) for c in found] == [(exact, "exact")]

    async def test_a_closer_typo_ranks_first_within_the_fuzzy_tier(
        self, clients: ClientRepository, candidates: ClientCandidateRepository
    ):
        start = datetime(2026, 12, 11, tzinfo=UTC)
        close = make_client(first_name="Jon", email="j1@example.com", created_at=start)
        far = make_client(
            first_name="Jon",
            last_name="Doer",
            email="j2@example.com",
            created_at=start + timedelta(1),
        )
        await clients.add(close)
        await clients.add(far)
        self.script(
            candidates,
            "John Doe",
            candidate(far, "fuzzy", "first_name", "last_name", similarity=0.38),
            candidate(close, "fuzzy", "first_name", "last_name", similarity=0.55),
        )

        found = await candidates.find("John Doe", limit=POOL)

        # The older client comes first: closeness outranks recency within the tier.
        assert [(c.client, c.tier) for c in found] == [(close, "fuzzy"), (far, "fuzzy")]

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
        self.script(
            candidates, "doe", *(candidate(c, "substring", "last_name", "email") for c in added)
        )

        found = await candidates.find("doe", limit=2)

        assert [c.client for c in found] == [added[3], added[2]]
