"""In-memory client candidates: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`.

Measures the same `MatchSignals` as `postgres.py` in Python; the shared contract suite keeps them
equal. Known gaps against Postgres: accents are folded with Unicode decomposition (`unaccent`
also maps letters such as `ø` and `ß`), letters and digits are Unicode ones (Postgres
`[:alnum:]` follows the database locale), and description words match exactly — no English
stemming (`vineyards` ≠ `vineyard`) and no stop-word removal.
"""

import re
from datetime import datetime
from uuid import UUID

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField
from search_api.search.matching import (
    FUZZY_THRESHOLD,
    TIER_ORDER,
    MatchSignals,
    to_candidate,
)
from search_api.search.normalizer import fold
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
        found.sort(key=_rank_key, reverse=True)
        return found[:limit]


def _rank_key(candidate: ClientCandidate) -> tuple[int, float, datetime, UUID]:
    """The ORDER BY of `postgres.py`: strongest tier, closest typo (fuzzy only), newest."""
    closeness = candidate.similarity if candidate.tier == "fuzzy" else 0.0
    created = candidate.client.created_at
    return -TIER_ORDER.index(candidate.tier), closeness, created, candidate.client.id


def _signals(client: Client, query: str) -> MatchSignals:
    first, last, email = fold(client.first_name), fold(client.last_name), fold(client.email)
    identifiers: dict[ClientField, str] = {"first_name": first, "last_name": last, "email": email}
    terms = query.split()
    names = [_word_start(term) for term in terms]
    emails = [_word_start(term, skip_last_word=True) for term in terms]
    hits = {  # field → does each term match it?
        field: [bool(p.search(text)) for p in (emails if field == "email" else names)]
        for field, text in identifiers.items()
    }
    name_similarity = similarity(query, f"{first} {last}")
    email_similarity = similarity(query, _words(email))
    return MatchSignals(
        exact=query in {email, first, last, f"{first} {last}", f"{last} {first}"},
        term_fields=[field for field, matched in hits.items() if any(matched)],
        all_terms=all(any(fields) for fields in zip(*hits.values(), strict=True)),  # per term
        name_fuzzy=name_similarity >= FUZZY_THRESHOLD,
        email_fuzzy=email_similarity >= FUZZY_THRESHOLD,
        similarity=max(name_similarity, email_similarity),
        description=_describes(fold(client.description or ""), query),
    )


def _word_start(term: str, *, skip_last_word: bool = False) -> re.Pattern[str]:
    """`postgres._word_start_regex` in Python: no letter or digit right before the term (`ann`
    starts `Anna`, not `Joanna`) unless it begins with a symbol; with `skip_last_word`, a term of
    letters and digits must not start the last word (`com` in `@neviswealth.com`)."""
    start = r"(?<![^\W_])" if term[0].isalnum() else ""
    end = r"(?![^\W_]*$)" if skip_last_word and term.isalnum() else ""
    return re.compile(start + re.escape(term) + end)


def _describes(description: str, query: str) -> bool:
    """Every word of the query is a word of the description."""
    wanted = set(_words(query).split())
    return bool(wanted) and wanted <= set(_words(description).split())


def _words(text: str) -> str:
    """`tanaka-family-office.jp` → `tanaka family office jp`."""
    return _NON_WORD.sub(" ", text).strip()
