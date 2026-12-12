"""Client match rules (pure, D-006): what an adapter measured → tier and matched fields.

The Postgres adapter measures `MatchSignals` in SQL and classifies them here, so the tier rules
live in one place (the in-memory Fake's plain substring fallback reuses them, D-063). All text
is compared folded: lower case, accents removed (`unaccent`).
"""

import re

from pydantic import BaseModel, Field

from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField, MatchTier

# Minimum trigram similarity for a fuzzy match (Postgres `pg_trgm.similarity_threshold`, set
# per query). `jon doe` → `john doe` is 0.55, `jane doe` 0.42; unrelated names score < 0.3.
FUZZY_THRESHOLD = 0.3

NAME_FIELDS: list[ClientField] = ["first_name", "last_name"]

# Strongest first; candidate pools are ordered by it before they are capped.
TIER_ORDER: tuple[MatchTier, ...] = ("exact", "substring", "fuzzy", "description")


class MatchSignals(BaseModel):
    """What one client's fields say about one query."""

    exact: bool = Field(description="Query equals the email, a name or the full name (any order).")
    term_fields: list[ClientField] = Field(
        description="Identifier fields (names, email) where at least one query term starts a word."
    )
    all_terms: bool = Field(
        description="Every query term starts a word of a name or the email (not its top-level "
        "domain: `com` alone matches no `.com` address)."
    )
    name_fuzzy: bool = Field(description="Full name trigram similarity ≥ FUZZY_THRESHOLD.")
    email_fuzzy: bool = Field(description="Email words trigram similarity ≥ FUZZY_THRESHOLD.")
    similarity: float = Field(ge=0, le=1, description="Best of the two trigram similarities.")
    description: bool = Field(description="Every query word is a word of the description.")


def to_candidate(client: Client, signals: MatchSignals) -> ClientCandidate | None:
    """The strongest tier the signals support, or None when nothing matched.

    Exact and substring matches report the fields holding a query term; fuzzy matches report the
    fields that were close; a description match is always reported.
    """
    fuzzy_fields: list[ClientField] = list(NAME_FIELDS) if signals.name_fuzzy else []
    if signals.email_fuzzy:
        fuzzy_fields.append("email")
    described: list[ClientField] = ["description"] if signals.description else []
    tier: MatchTier
    if signals.exact:
        tier, fields = "exact", signals.term_fields
    elif signals.all_terms:
        tier, fields = "substring", signals.term_fields
    elif fuzzy_fields:
        tier, fields = "fuzzy", fuzzy_fields
    elif described:
        tier, fields = "description", []
    else:
        return None
    return ClientCandidate(
        client=client,
        matched_fields=[*fields, *described],
        tier=tier,
        similarity=signals.similarity,
    )


# Agent nouns and their verbs can stem differently in Postgres English.
_ROLE_VERBS = {"owner": "owns", "founder": "founded", "manager": "manages"}
_ROLE = re.compile(r"\b(owner|founder|manager)s?\b")


def description_variant(query: str) -> str:
    """Rewrite whole role nouns only, retaining the rest of the folded query."""
    return _ROLE.sub(lambda m: _ROLE_VERBS[m[1]], query)
