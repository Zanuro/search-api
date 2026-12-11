"""Ranking (pure, D-014): retrieval candidates → scored, ordered, capped hits."""

from collections.abc import Sequence

from search_api.domain.search import ClientCandidate, ClientField, ClientHit, MatchTier

DEFAULT_LIMIT = 20

FIELD_ORDER: tuple[ClientField, ...] = ("first_name", "last_name", "email", "description")

# D-006 tiers in non-overlapping score bands, highest first. Fuzzy matches spread over
# FUZZY_BASE..FUZZY_BASE + FUZZY_SPAN by trigram similarity, so a closer typo ranks higher but
# never reaches a substring match nor falls to a description-only match.
EXACT_SCORE = 1.0
SUBSTRING_SCORE = 0.8
FUZZY_BASE = 0.5
FUZZY_SPAN = 0.2
DESCRIPTION_SCORE = 0.4


def rank_clients(
    query: str, candidates: Sequence[ClientCandidate], limit: int = DEFAULT_LIMIT
) -> list[ClientHit]:
    """Best tier first; equal scores → newest client first; at most `limit` hits."""
    hits = [
        ClientHit(
            score=_score(candidate.tier, candidate.similarity),
            matched_fields=[field for field in FIELD_ORDER if field in candidate.matched_fields],
            matched_terms=[query],
            client=candidate.client,
        )
        for candidate in candidates
    ]
    hits.sort(key=lambda hit: (hit.score, hit.client.created_at), reverse=True)
    return hits[:limit]


def _score(tier: MatchTier, similarity: float) -> float:
    match tier:
        case "exact":
            return EXACT_SCORE
        case "substring":
            return SUBSTRING_SCORE
        case "fuzzy":
            return FUZZY_BASE + FUZZY_SPAN * similarity
        case "description":
            return DESCRIPTION_SCORE
