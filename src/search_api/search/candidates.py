"""Port for retrieval channels (D-014): they find candidates; the ranker orders them.

Adapters: `in_memory` (tests, offline) and `postgres`.
"""

from collections.abc import AsyncIterator, Sequence
from typing import Protocol
from uuid import UUID

from search_api.domain.search import (
    ClientCandidate,
    DocumentCandidate,
    DocumentSummary,
    QueryExpansion,
)
from search_api.embeddings import Vector

# Highlight snippets: at most this many fragments of at most this many words (`ts_headline`).
HIGHLIGHT_MAX_FRAGMENTS = 2
HIGHLIGHT_MAX_WORDS = 35
# Between fields in the text a snippet is cut from.
HIGHLIGHT_SEPARATOR = " — "
# Concept-map evidence (D-005) counts half as much as the query's own words: a document matching
# what the advisor typed ranks above one matching only what the query stands for.
EXPANSION_WEIGHT = 0.5


class ClientCandidateRepository(Protocol):
    async def owners(self, names: list[str]) -> tuple[str, list[UUID]] | None:
        """First exact name in priority order, with all matching owners who have documents."""
        ...

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        """Clients the query matches, each with its tier (`domain.search.MatchTier`), the
        fields that matched and its trigram similarity; strongest tier first, then closest typo,
        then newest; at most `limit`.

        `query` is normalised text (`search/normalizer.py`), matched literally, ignoring letter
        case and accents. Rules: `search/matching.py`.
        """
        ...


class DocumentCandidateRepository(Protocol):
    def pdf_texts(self, ids: list[UUID]) -> AsyncIterator[tuple[UUID, str, list[int]]]:
        """Stream extracted text and page starts only for PDFs on the requested page."""
        ...

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        """Top chunks within the owners and all requested years, best per document."""
        ...

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        """Documents holding every word of the query in their title, tags or content (English
        full-text search, D-033), or an expansion's phrase and every word of its context
        (concept map, D-005). Each comes with the terms that matched (the query, then the
        expansion phrases in the given order), the fields holding a query word or a matched
        phrase, its channel rank (title > tags > content, expansion matches
        EXPANSION_WEIGHT of a query match) and a highlight snippet; best rank first, then newest;
        at most `limit`.

        `query` and the contexts are normalised text (`search/normalizer.py`), read as plain
        words: search operators are never interpreted; letter case and accents are ignored.
        """
        ...


def semantic_candidate(
    document: DocumentSummary, text: str, similarity: float, ordinal: int
) -> DocumentCandidate:
    # Similar passages provide context without claiming a literal term matched.
    return DocumentCandidate(
        document=document,
        ordinal=ordinal,
        matched_fields=["content"],
        matched_terms=[],
        rank=max(similarity, 0.0),
        highlight=" ".join(text.split()[:HIGHLIGHT_MAX_WORDS])[:300],
    )
