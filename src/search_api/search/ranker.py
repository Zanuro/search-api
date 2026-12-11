"""Ranking (pure, D-014): retrieval candidates → scored, ordered, capped hits."""

from collections.abc import Sequence

from search_api.domain.search import ClientCandidate, ClientField, ClientHit

DEFAULT_LIMIT = 20

FIELD_ORDER: tuple[ClientField, ...] = ("first_name", "last_name", "email", "description")

# D-006 tiers, highest first: identifier (name / email) substring > description only.
IDENTIFIER_SCORE = 0.8
DESCRIPTION_SCORE = 0.5


def rank_clients(
    query: str, candidates: Sequence[ClientCandidate], limit: int = DEFAULT_LIMIT
) -> list[ClientHit]:
    """Best tier first; equal scores → newest client first; at most `limit` hits."""
    hits = [
        ClientHit(
            score=_score(candidate.matched_fields),
            matched_fields=[field for field in FIELD_ORDER if field in candidate.matched_fields],
            matched_terms=[query],
            client=candidate.client,
        )
        for candidate in candidates
    ]
    hits.sort(key=lambda hit: (hit.score, hit.client.created_at), reverse=True)
    return hits[:limit]


def _score(fields: Sequence[ClientField]) -> float:
    return DESCRIPTION_SCORE if set(fields) <= {"description"} else IDENTIFIER_SCORE
