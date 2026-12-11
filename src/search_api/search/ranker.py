"""Ranking (pure, D-014): retrieval candidates → scored, ordered, capped hits."""

from collections.abc import Sequence

from search_api.domain.search import (
    LIMIT_DEFAULT,
    ClientCandidate,
    ClientField,
    ClientHit,
    DocumentCandidate,
    DocumentField,
    DocumentHit,
    MatchTier,
    SearchHit,
)

FIELD_ORDER: tuple[ClientField, ...] = ("first_name", "last_name", "email", "description")
DOCUMENT_FIELD_ORDER: tuple[DocumentField, ...] = ("title", "content")

# D-006 tiers in non-overlapping score bands, highest first. Fuzzy matches spread over
# FUZZY_BASE..FUZZY_BASE + FUZZY_SPAN by trigram similarity, so a closer typo ranks higher but
# never reaches a substring match nor falls to a description-only match.
EXACT_SCORE = 1.0
SUBSTRING_SCORE = 0.8
FUZZY_BASE = 0.5
FUZZY_SPAN = 0.2
DESCRIPTION_SCORE = 0.4


def rank_clients(
    query: str, candidates: Sequence[ClientCandidate], limit: int = LIMIT_DEFAULT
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


def rank_documents(candidates: Sequence[DocumentCandidate]) -> list[DocumentHit]:
    """Scores normalised to the best candidate (D-011): the best document scores 1.0, the rest
    their share of its channel rank. Equal scores → newest document first. Each hit reports the
    terms its candidate matched, concept-map expansions included (D-005)."""
    best = max((candidate.rank for candidate in candidates), default=0.0)
    hits = [
        DocumentHit(
            score=candidate.rank / best if best > 0 else 1.0,
            matched_fields=[f for f in DOCUMENT_FIELD_ORDER if f in candidate.matched_fields],
            matched_terms=candidate.matched_terms,
            highlight=candidate.highlight,
            document=candidate.document,
        )
        for candidate in candidates
    ]
    hits.sort(key=lambda hit: (hit.score, hit.created_at), reverse=True)
    return hits


def merge(
    client_hits: Sequence[ClientHit], document_hits: Sequence[DocumentHit], limit: int
) -> list[SearchHit]:
    """One list by score (D-011); equal scores → clients first, then newest; at most `limit`."""
    hits: list[SearchHit] = [*client_hits, *document_hits]
    hits.sort(key=lambda hit: hit.created_at, reverse=True)
    hits.sort(key=lambda hit: (-hit.score, hit.type != "client"))  # stable: keeps newest first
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
