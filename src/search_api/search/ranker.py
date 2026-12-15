"""Ranking (pure, D-014): retrieval candidates → scored, ordered, capped hits."""

from collections.abc import Sequence
from uuid import UUID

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
DOCUMENT_FIELD_ORDER: tuple[DocumentField, ...] = ("title", "content", "tags")

# D-006 tiers in non-overlapping score bands, highest first. Fuzzy matches spread over
# FUZZY_BASE..FUZZY_BASE + FUZZY_SPAN by trigram similarity, so a closer typo ranks higher but
# never reaches a substring match nor falls to a description-only match.
EXACT_SCORE = 1.0
SUBSTRING_SCORE = 0.8
FUZZY_BASE = 0.5
FUZZY_SPAN = 0.2
DESCRIPTION_SCORE = 0.4
# D-064: the best document tops out at the top of the typo band, below every identifier match,
# so an exact or substring client always lists above documents in a mixed search.
DOCUMENT_CEILING = FUZZY_BASE + FUZZY_SPAN
RRF_K = 60
SEMANTIC_FLOOR = 0.67
EXTRA_DOCUMENT_FLOOR = 0.75


def rank_clients(
    query: str, candidates: Sequence[ClientCandidate], limit: int = LIMIT_DEFAULT
) -> list[ClientHit]:
    """Best tier first; equal scores → newest client first; at most `limit` hits."""
    # A shared surname or domain alone can look like a typo. Keep suggestions for
    # single words and misspellings, but skip them on exact multiword or email lookups.
    if (" " in query or "@" in query) and any(c.tier == "exact" for c in candidates):
        candidates = [
            c for c in candidates if c.tier != "fuzzy" or "description" in c.matched_fields
        ]
    hits = [
        ClientHit(
            score=_score(candidate.tier, candidate.similarity),
            matched_fields=[field for field in FIELD_ORDER if field in candidate.matched_fields],
            matched_terms=[query],
            client=candidate.client,
        )
        for candidate in candidates
    ]
    hits.sort(key=lambda hit: (hit.score, hit.client.created_at, hit.client.id), reverse=True)
    return hits[:limit]


def _semantic_hits(
    lexical: Sequence[DocumentCandidate], semantic: Sequence[DocumentCandidate]
) -> list[DocumentCandidate]:
    """Require stronger similarity to introduce an extra record beside direct evidence."""
    matched = {c.document.id for c in lexical}
    return [
        c
        for c in semantic
        if c.rank >= SEMANTIC_FLOOR
        and (not matched or c.document.id in matched or c.rank >= EXTRA_DOCUMENT_FLOOR)
    ]


def rank_documents(
    candidates: Sequence[DocumentCandidate], semantic: Sequence[DocumentCandidate] = ()
) -> list[DocumentHit]:
    """Reciprocal rank fusion, ties sharing a position. Prefer lexical evidence for display."""
    scores: dict[UUID, float] = {}
    evidence: dict[UUID, DocumentCandidate] = {}
    for channel in (candidates, _semantic_hits(candidates, semantic)):
        previous = None
        position = 0
        for index, candidate in enumerate(sorted(channel, key=lambda c: -c.rank), 1):
            if candidate.rank != previous:
                position, previous = index, candidate.rank
            key = candidate.document.id
            evidence.setdefault(key, candidate)
            scores[key] = scores.get(key, 0.0) + 1 / (RRF_K + position)

    best = max(scores.values(), default=0.0)
    # Without agreement the best document ties a description match, below identifiers.
    ceiling = DESCRIPTION_SCORE if best <= 1 / (RRF_K + 1) else DOCUMENT_CEILING
    hits = [
        DocumentHit(
            score=(scores[key] / best) * ceiling,
            matched_fields=[f for f in DOCUMENT_FIELD_ORDER if f in candidate.matched_fields],
            matched_terms=candidate.matched_terms,
            highlight=candidate.highlight,
            ordinal=candidate.ordinal,
            document=candidate.document,
        )
        for key, candidate in evidence.items()
    ]
    hits.sort(key=lambda hit: (hit.score, hit.created_at, hit.document.id), reverse=True)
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
