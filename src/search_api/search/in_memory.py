"""In-memory client candidates: the Fake for the unit lane and `SEARCH_API_USE_FAKES` (D-063).

Tests script the candidates a query returns, as Postgres would match them. An unscripted query
gets a plain case-insensitive substring match, so fakes mode still finds clients in a demo.
Real matching (word starts, typos, accents, stemming) is Postgres-only, tested in `tests/db`.
"""

import re
from datetime import datetime
from uuid import UUID

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField
from search_api.search.matching import TIER_ORDER, MatchSignals, description_variant, to_candidate
from search_api.search.normalizer import fold

IDENTIFIERS: tuple[ClientField, ...] = ("first_name", "last_name", "email")


class InMemoryClientCandidates:
    def __init__(self, clients: InMemoryClientRepository) -> None:
        self._clients = clients
        self._scripted: dict[str, list[ClientCandidate]] = {}

    def script(self, query: str, *candidates: ClientCandidate) -> None:
        """`find(query)` returns these candidates, ordered and capped like Postgres."""
        self._scripted[query] = list(candidates)

    async def owners(self, names: list[str]) -> tuple[str, list[UUID]] | None:
        for name in names:
            ids = [
                c.id
                for c in self._clients.list_all()
                if fold(name)
                in {fold(c.first_name), fold(c.last_name), fold(f"{c.first_name} {c.last_name}")}
            ]
            if ids:
                return name, ids
        return None

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        if not query.strip():
            return []
        found = self._scripted.get(query)
        if found is None:
            clients = self._clients.list_all()
            found = [c for client in clients if (c := _substring(client, fold(query)))]
        return sorted(found, key=_rank_key, reverse=True)[:limit]


def _rank_key(candidate: ClientCandidate) -> tuple[int, float, datetime, UUID]:
    """The ORDER BY of `postgres.py`: strongest tier, closest typo (fuzzy only), newest."""
    closeness = candidate.similarity if candidate.tier == "fuzzy" else 0.0
    created = candidate.client.created_at
    return -TIER_ORDER.index(candidate.tier), closeness, created, candidate.client.id


def _substring(client: Client, query: str) -> ClientCandidate | None:
    fields = [field for field in IDENTIFIERS if query in fold(getattr(client, field))]
    signals = MatchSignals(
        exact=False,
        term_fields=fields,
        all_terms=bool(fields),
        name_fuzzy=False,
        email_fuzzy=False,
        similarity=0.0,
        description=_description(query, fold(client.description)),
    )
    return to_candidate(client, signals)


def _description(query: str, text: str) -> bool:
    if query in text:
        return True
    variant = description_variant(query)
    if variant == query:
        return False

    def words(value: str) -> set[str]:
        return {
            word[:-3] + "y" if word.endswith("ies") else word
            for word in re.findall(r"\w+", value)
            if word not in {"of", "a", "the"}
        }

    return words(variant) <= words(text)
