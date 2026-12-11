"""In-memory client candidates: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`.

Measures the same `MatchSignals` as `postgres.py` in Python; the shared contract suite keeps them
equal. Known gaps against Postgres: accents are folded with Unicode decomposition (`unaccent`
also maps letters such as `ø` and `ß`), and description words match exactly — no English
stemming (`vineyards` ≠ `vineyard`) and no stop-word removal.
"""

import re
import unicodedata

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField
from search_api.search.matching import (
    FUZZY_THRESHOLD,
    TIER_ORDER,
    MatchSignals,
    to_candidate,
)
from search_api.search.trigram import similarity

_NON_WORD = re.compile(r"[\W_]+")


class InMemoryClientCandidates:
    def __init__(self, clients: InMemoryClientRepository) -> None:
        self._clients = clients

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        if not query.split():  # no terms: `all([])` would match every client
            return []
        folded = fold(query)
        found = [
            candidate
            for client in self._clients.list_all()
            if (candidate := to_candidate(client, _signals(client, folded)))
        ]
        found.sort(key=lambda c: (c.client.created_at, c.client.id.bytes), reverse=True)
        found.sort(key=lambda c: (TIER_ORDER.index(c.tier), -c.similarity))  # stable
        return found[:limit]


def fold(text: str) -> str:
    """Lower case without accents: `María` → `maria` (Python's stand-in for `search_fold`)."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _signals(client: Client, query: str) -> MatchSignals:
    first, last, email = fold(client.first_name), fold(client.last_name), fold(client.email)
    identifiers: dict[ClientField, str] = {"first_name": first, "last_name": last, "email": email}
    terms = query.split()
    name_similarity = similarity(query, f"{first} {last}")
    email_similarity = similarity(query, _words(email))
    return MatchSignals(
        exact=query in {email, first, last, f"{first} {last}", f"{last} {first}"},
        term_fields=[f for f, text in identifiers.items() if any(t in text for t in terms)],
        all_terms=all(any(t in text for text in identifiers.values()) for t in terms),
        name_fuzzy=name_similarity >= FUZZY_THRESHOLD,
        email_fuzzy=email_similarity >= FUZZY_THRESHOLD,
        similarity=max(name_similarity, email_similarity),
        description=_describes(fold(client.description or ""), query),
    )


def _describes(description: str, query: str) -> bool:
    """Every word of the query is a word of the description."""
    wanted = set(_words(query).split())
    return bool(wanted) and wanted <= set(_words(description).split())


def _words(text: str) -> str:
    """`tanaka-family-office.jp` → `tanaka family office jp`."""
    return _NON_WORD.sub(" ", text).strip()
