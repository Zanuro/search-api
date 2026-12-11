"""In-memory client candidates: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`.

Mirrors the substring matching of `postgres.py`; the shared contract suite keeps them equal.
"""

import re

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField

_NON_WORD = re.compile(r"[\W_]+")


class InMemoryClientCandidates:
    def __init__(self, clients: InMemoryClientRepository) -> None:
        self._clients = clients

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        needle = query.lower()
        found = [
            ClientCandidate(client=client, matched_fields=fields)
            for client in self._clients.list_all()
            if (fields := _matched_fields(client, needle))
        ]
        found.sort(key=lambda c: (c.client.created_at, c.client.id.bytes), reverse=True)
        return found[:limit]


def _matched_fields(client: Client, needle: str) -> list[ClientField]:
    local_part, _, domain = client.email.partition("@")
    texts: dict[ClientField, list[str]] = {
        "first_name": [client.first_name],
        "last_name": [client.last_name],
        "email": [client.email, _words(local_part), _words(domain)],
        "description": [client.description or ""],
    }
    fields: list[ClientField] = [
        field for field, values in texts.items() if any(needle in v.lower() for v in values)
    ]
    # A query spanning the full name (`sofia rossi`) matched both name fields.
    full_name = f"{client.first_name} {client.last_name}".lower()
    if needle in full_name and not {"first_name", "last_name"} & set(fields):
        fields = ["first_name", "last_name", *fields]
    return fields


def _words(text: str) -> str:
    """`tanaka-family-office.jp` → `tanaka family office jp`."""
    return _NON_WORD.sub(" ", text).strip()
